"""Directory facts. Keep each publisher's scope, dates and identifier."""
from datetime import datetime, timezone
from html import unescape
import re
import time

MB = 'https://web.gov.mb.ca/school/school?action=singleschool&name='
NL = 'https://nlschools.ca/schools/schoolprofile.jsp?id='


def plain(fragment):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def manitoba_page(raw):
    # The public HTML sometimes inserts this empty anchor inside a school
    # name or even inside another tag. Only remove this exact empty marker.
    return raw.replace(b'<a href="/40x-page.html"> </a>', b'').decode('cp1252')


def manitoba_names(raw):
    page = manitoba_page(raw)
    total = re.search(r'search yielded (\d+) result', page)
    links = re.findall(r'<a href="school\?action=singleschool&name=(\d+)">(.*?)</a>', page, re.S)
    if not total or int(total[1]) != len(links) or len(dict(links)) != len(links):
        raise ValueError('Incomplete Manitoba directory index')
    result = {}
    for key, title in links:
        name, _, number = plain(title).rpartition('#')
        if number != key or not name.strip():
            raise ValueError('Unexpected Manitoba school link')
        result[key] = name.strip()
    return result


def manitoba_profile(raw, key, checked):
    page = manitoba_page(raw)
    block = re.search(r'<div class="sc_name">(.*?)</div>\s*<div>(.*?)</div>\s*<div class="sc_div">(.*?)</div>', page, re.S)
    if not block or plain(block[1]).rpartition('#')[2] != key:
        raise ValueError('Unexpected Manitoba school profile ' + key)
    lines = [plain(x) for x in re.split(r'<br\s*/?>', block[2], flags=re.I)]
    place = next((i for i, line in enumerate(lines) if line.endswith(', Manitoba')), None)
    if place is None:
        raise ValueError('Review Manitoba mailing address ' + key)
    fields = dict(line.split(':', 1) for line in lines[place+1:] if ':' in line)
    postal = next((line for line in lines[place+1:] if re.fullmatch(r'[A-Z]\d[A-Z] ?\d[A-Z]\d', line, re.I)), '')
    return dict(name=plain(block[1]).rpartition('#')[0].strip(), address=', '.join(x for x in lines[:place] if x),
                city=lines[place].removesuffix(', Manitoba'), postal=postal,
                operator=plain(block[3]), phone=fields.get('Phone','').strip(),
                grades=fields.get('Grades','').strip(), program=fields.get('Program','').strip(),
                checked=checked)


def rotate_profiles(names, saved, batch, fetch, pause=time.sleep):
    """Always check new numbers, then work through the oldest profiles first."""
    if type(batch) is not int or batch < 1:
        raise ValueError('Manitoba batch must be positive')
    profiles = {k:saved[k] for k in names if k in saved and saved[k].get('name')==names[k]}
    queue = sorted(set(names)-set(profiles))
    queue += sorted(profiles, key=lambda k:(profiles[k]['checked'], k))[:batch]
    for key in queue:
        pause(0.35)
        raw = fetch(MB+key)[0]
        profiles[key] = manitoba_profile(raw, key, datetime.now(timezone.utc).isoformat(timespec='seconds'))
        if profiles[key]['name'] != names[key]:
            raise ValueError('Manitoba profile no longer matches index '+key)
    return profiles


def manitoba(names, profiles):
    for key, name in names.items():
        r = profiles[key]
        group = r['operator']
        yield dict(key=key, name=name, province='MB', city=r['city'],
                   kind=group if group in ('Adult Learning Centres','First Nations Schools') else 'Directory entry',
                   address=r['address'], postal=r['postal'], operator=group, phone=r['phone'],
                   url=MB+key, programs=[p.strip() for p in r['program'].split(',') if p.strip()],
                   details={'School number':key, 'Grades':r['grades'], 'Programs':r['program'],
                            'Profile checked (UTC)':r['checked'][:10]})


def saskatchewan(rows):
    for r in rows:
        if r['School Inactive Date'].strip() or r['Mailing Province State'].strip() != 'SK':
            continue
        city = r['Mailing Municipality'].strip()
        yield dict(key=r['School Number'], name=r['School Name'], province='SK',
                   city=city.title() if city.isupper() else city, kind='Registry entry · mailing location',
                   address=r['Mailing Address Line'], postal=r['Mailing Postal Code'],
                   phone=r['School Primary Phone #'],
                   details={'School number':r['School Number'], 'Mailing municipality':city,
                            'Registry status':'No inactive date in this edition. Confirm current operation.'})


def newfoundland(raw):
    page = raw.decode('utf-8-sig')
    found = 0
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', page, re.I|re.S):
        if 'schoolprofile.jsp?id=' not in row:
            continue
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.I|re.S)
        profile = re.search(r'schoolprofile\.jsp\?id=(\d+)', cells[0]) if cells else None
        if len(cells) != 12 or not profile or '/maps/place/' not in cells[6]:
            raise ValueError('Review NLSchools directory columns')
        name, number, _, grades, _, address, city, postal, _, _, _, _ = map(plain,cells)
        found += 1
        yield dict(key=number, name=name, province='NL', city=city, kind='NLSchools',
                   address=address, postal=postal, url=NL+profile[1],
                   details={'Department ID':number,'Grades (publisher codes)':grades})
    if not found or found != len(set(re.findall(r'schoolprofile\.jsp\?id=(\d+)',page,re.I))):
        raise ValueError('Incomplete NLSchools directory')


def francophone(raw):
    """Join the board's map labels to the per-school links by published name."""
    page = raw.decode('utf-8-sig')
    links = {}
    for card in re.split(r'<h3 class="elementor-heading-title elementor-size-default">',page)[1:]:
        name = plain(card.split('</h3>',1)[0])
        match = re.search(r'href="https://csfp\.nl\.ca/([a-z0-9-]+)/"',card)
        if name.startswith('École '):
            if not match or name in links or match[1] in links.values():
                raise ValueError('Missing or duplicate French school link')
            links[name] = match[1]
    seen = set()
    for card in page.split('<h3 class="ekit-hotspot-title">')[1:]:
        name = plain(card.split('</h3>',1)[0])
        parts = re.findall(r'<p>(.*?)</p>',card.split('</div>',1)[0],re.S)
        if name not in links or len(parts)<2 or name in seen:
            raise ValueError('Review the French school board directory')
        seen.add(name)
        place, grades = map(plain,parts[:2])
        if not place or not grades:
            raise ValueError('Missing French school location or grades')
        city = "St. John's" if place=='Saint-Jean' else place
        yield dict(key=links[name], name=name, province='NL', city=city,
                   kind='French-language school', operator='Conseil scolaire francophone provincial',
                   aliases=name+' · Saint-Jean' if city!=place else '',
                   programs=['French first language'], url='https://csfp.nl.ca/'+links[name]+'/',
                   details={'Community as published':place,'Grades as published':grades})
    if not seen or seen!=set(links):
        raise ValueError('French school map and directory disagree')
