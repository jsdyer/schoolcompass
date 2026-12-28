"""Build static, crawlable examples with the same point lookup the browser uses."""
import json
from hashlib import sha256
import subprocess
from html import escape as h
from search_metadata import add_search_metadata
from school_guides import campus_points, school_guides, school_page, school_index

NOTE = ('A point on a boundary can match both neighbours. Overlapping areas can also return multiple names. '
        'The board confirms the applicable school and program for a residential address, enrolment and available space.')


def number(point):
    return f'{point[1]:.7f}, {point[0]:.7f}'


def match_cards(matches, data):
    cards = []
    for row in matches:
        district, level = row['district'], row['level']
        source = next(l for l in data['layers'] if (l['district'],l['level']) == (district,level))
        cards.append(f'<article><p class="eyebrow">{h(district)} · {h(level)}</p><h3>{h(row["name"])}</h3>'
                     f'<p>{"On boundary" if row["status"]=="boundary" else "Inside published area"} · {h(source["edition"])}</p>'
                     f'<a href="{h(data["districts"][district]["registration"])}">{h(district)} school registration</a></article>')
    return ''.join(cards)


def write_pages(root, out, tool, capture, selected, slugify):
    data = json.loads((out/'data/catchments.json').read_text())
    points = campus_points(capture,selected)
    matched = json.loads(subprocess.check_output(['node',str(root/'scripts/catchment_examples.mjs'),str(out/'data/catchments.json'), json.dumps(points)]))
    guides = school_guides(capture,data,selected,matched,slugify)
    pages = []
    examples = data['examples']
    default = next(iter(examples))

    def page(slug, title, description, body):
        prefix = '../../' if slug else '../'
        route = tool['url']+'catchments/'+(slug+'/' if slug else '')
        body = body.replace('</p>', '</p><p data-coolcode-commitments>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p>', 1)
        header = f'<header><a href="{prefix}">CoolCode / SchoolCompass</a><nav><a href="{prefix}communities/">Community guides</a><a href="https://coolcode.ca/">CoolCode</a></nav></header>'
        html = f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{h(description)}"><title>{h(title)} · SchoolCompass</title><link rel="stylesheet" href="{prefix}style.css?v=answers"><link rel="stylesheet" href="{prefix}catchments/catchments.css?v=answers"><link rel="icon" href="{prefix}favicon.svg?v=2"><meta name="theme-color" content="#173e92"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="schoolcompass">{header}<main class="catch-main">{body}</main><footer><a href="https://coolcode.ca/report/?tool=schoolcompass">Report an issue</a></footer></body></html>'''
        target = out/'catchments'/slug
        target.mkdir(parents=True, exist_ok=True)
        (target/'index.html').write_text(add_search_metadata(html, dict(tool, url=route, description=description, title=title)))
        pages.append('https://coolcode.ca'+route)

    sources = '<section><h2>Boundary sources and dates</h2><ul class="sources">'+''.join(
        f'<li><a href="{h(l["source"])}">{h(data["districts"][l["district"]]["publisher"])} · {h(l["level"])}</a> — {len(l["features"])} boundary records, {h(l["edition"])}.</li>' for l in data['layers'])+'</ul><p>Files checked '+h(data['checked_at'][:10])+'. A layer edit date identifies a GIS update. Effective attendance dates and program rules come from the district.</p><p>Address matching uses the <a href="https://digital.gov.bc.ca/bcgov-common-components/bc-address-geocoder/">BC Address Geocoder</a>, Province of British Columbia. Boundaries are credited to their publishers above.</p></section>'
    related = '<p><a href="https://coolcode.ca/field-notes/schools-care-homes-and-trade-licences/">Field note on using public directories</a></p>'
    examples_list = '<section><h2>Catchments at public landmarks</h2><div class="example-grid">'+''.join(
        f'<article><p class="eyebrow">{h(x["district"])}</p><h3><a href="{h(k)}/">{h(x["name"])}</a></h3><p>{h(x["address"])}</p></article>' for k,x in examples.items())+'</div></section>'
    content = (root/'templates/catchment-search.html').read_text()
    values = {'coords':number(examples[default]['point']), 'default-place':h(examples[default]['name']),
              'buttons':''.join(f'<button type="button" data-example="{h(slug)}">{h(x["name"])}</button>' for slug,x in examples.items()),
              'default-matches':match_cards(matched[default],data), 'interpretation':NOTE}
    for key, value in values.items():
        content = content.replace('{{'+key+'}}',value)
    script_version = sha256((root/'web/catchments/lookup.mjs').read_bytes()).hexdigest()[:12]
    page('', 'Surrey and Vancouver school catchment lookup','Check an address or map point against published elementary and secondary school catchments in Surrey and Vancouver, BC.',content+school_index(guides)+examples_list+sources+related+f'<script type="module" src="lookup.mjs?v={script_version}"></script>')
    for slug, x in examples.items():
        matches = matched[slug]
        if not {r['level'] for r in matches if r['district']==x['district']} >= {'Elementary','Secondary'}:
            raise ValueError('Review public landmark coverage: ' + slug)
        names = ', '.join(r['name'] for r in matches)
        title = 'School catchments at '+x['name']
        description = x['address']+', '+x['district']+' is in the published catchments for '+names+'.'
        body = f'<h1>{h(title)}</h1><p class="intro">{h(description)}</p><p>This example uses the civic-address point of a public library. <a href="{h(x["source"])}">Library address and hours</a>.</p><p>Latitude, longitude: {number(x["point"])}. Address point from the BC Address Geocoder.</p><div class="match-list">{match_cards(matches,data)}</div><p>{NOTE}</p><p><a class="button" href="../?example={h(slug)}">Open this point on the map</a> <a href="{h(data["districts"][x["district"]]["locator"])}">Confirm with the district</a></p>'
        page(slug,title,description,body+sources+related)
    for key, guide in guides.items():
        page(key, *school_page(guide, data, guides))
    return pages, guides
