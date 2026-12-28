"""Reviewed BC elementary schools joined to uniquely matching district polygons."""
from datetime import date
from html import escape as h
from math import atan2, cos, degrees, hypot, isfinite, radians
import re
import sys

# Both district locators use Baragar. Never put personal inputs in these URLs.
LOCATORS = {
    'Surrey': 'https://mybaragar.com/index.cfm?DistrictCode=BC36&event=page.SchoolLocatorPublic',
    'Vancouver': 'https://mybaragar.com/index.cfm?DistrictCode=BC39&event=page.SchoolLocatorPublic',
}


def campus_points(capture, selected):
    ids = {'bc-schools-' + item['number'] for item in selected}
    points = {}
    for row in capture['records']:
        if row['id'] in ids:
            point = [row.get('longitude'), row.get('latitude')]
            if all(isinstance(n, (float, int)) and isfinite(n) for n in point):
                points[row['id']] = {'point': point}
    return points


def edition_matches(source, layer, school_year, checked):
    # The directory describes programs for a school year. A GIS edit only dates
    # a map, so keep the two labels separate even when the calendar years agree.
    if not re.fullmatch(r'20\d\d/20\d\d', school_year or ''):
        return False
    first, last = map(int, school_year.split('/'))
    if last != first + 1 or source.get('edition') != school_year + ' school year':
        return False
    try:
        retrieved = date.fromisoformat(source['retrieved_at'][:10])
        observed = date.fromisoformat(checked[:10])
        if layer['district'] == 'Surrey':
            edited = date.fromisoformat(layer['edition'].removeprefix('Layer edited '))
            return edited <= observed and edited.year in (first, last) and retrieved.year >= first
        return layer['edition'] == f'{last} Elementary shapefile' and observed.year >= last and retrieved.year >= first
    except (ValueError, KeyError, TypeError):
        return False


def school_guides(capture, data, selected, matches, slugify):
    source = next((s for s in capture['sources'] if s['id'] == 'bc-schools'), {})
    records = {r['id']: r for r in capture['records'] if r['source_id'] == 'bc-schools'}
    guides = {}
    for item in selected:
        number, name, district = item['number'], item['name'], item['district']
        key = 'bc-schools-' + number
        row = records.get(key, {})
        details = row.get('details', {})
        layers = [l for l in data['layers'] if l['district'] == district and l['level'] == 'Elementary']
        hits = [m for m in matches.get(key, []) if m['level'] == 'Elementary']
        if not (district in LOCATORS and row.get('name') == name and row.get('kind') == 'Elementary'
                and row.get('operator') == row.get('community') == district and row.get('province') == 'BC'
                and details.get('Sector') == 'Public School' and details.get('School number') == number
                and row.get('record_url') and row.get('programs') and len(layers) == len(hits) == 1
                and hits[0]['district'] == district and hits[0]['status'] == 'inside'
                and hits[0]['name'].casefold() == name.removesuffix(' Elementary').casefold()
                and edition_matches(source, layers[0], details.get('School year'), data.get('checked_at'))):
            print('Omitting school guide pending source or boundary review:', key, file=sys.stderr)
            continue
        layer = layers[0]
        areas = [f for f in layer['features'] if f['name'] == hits[0]['name']]
        if len(areas) != 1:
            print('Omitting ambiguous school area:', key, file=sys.stderr)
            continue
        slug = slugify(name + ' ' + district)
        if slug in guides or slug in data['examples']:
            raise ValueError('Duplicate catchment guide ' + slug)
        guides[slug] = dict(item, row=row, source=source, layer=layer, area=areas[0])
    return guides


def segments(feature):
    # Exact endpoints, either direction. Corner contacts do not count.
    return {tuple(sorted((tuple(a), tuple(b)))) for polygon in feature['polygons']
            for ring in polygon for a, b in zip(ring, ring[1:]) if a != b}


def area_map(guide):
    area = guide['area']
    vertices = [point for polygon in area['polygons'] for point in polygon[0]]
    lons, lats = zip(*vertices)
    mid_lon, mid_lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    factor = cos(radians(mid_lat))
    width_degrees = (max(lons) - min(lons)) * factor
    height_degrees = max(lats) - min(lats)
    scale = min(396 / width_degrees, 290 / height_degrees)
    span = (f'The outer limits of the {h(guide["name"])} catchment span about '
            f'<strong>{width_degrees * 111.195:.1f} km</strong> east to west and '
            f'<strong>{height_degrees * 111.195:.1f} km</strong> north to south.')

    def project(p):
        return (240 + (p[0] - mid_lon) * factor * scale, 180 - (p[1] - mid_lat) * scale)

    def shape(feature, style):
        paths = []
        for poly in feature['polygons']:
            d = ''.join('M' + ' '.join('%.2f,%.2f' % project(p) for p in ring) + 'Z' for ring in poly)
            paths.append(f'<path class="{style}" fill-rule="evenodd" d="{d}"/>')
        return ''.join(paths)

    x, y = project((guide['row']['longitude'], guide['row']['latitude']))
    edges = segments(area)
    backdrop, marks, labels = [], [], []
    occupied = [(x, y)]
    for other in guide['layer']['features']:
        if other is area:
            continue
        shared = edges.intersection(segments(other))
        if not shared:
            continue
        # Mark one representative segment per neighbouring area. Prefer a long
        # segment with room for a legible badge, measured in viewBox units.
        candidates = []
        for a, b in shared:
            ax, ay = project(a)
            bx, by = project(b)
            px, py = (ax + bx) / 2, (ay + by) / 2
            if all(hypot(px - u, py - v) > 32 for u, v in occupied):
                candidates.append((hypot(ax - bx, ay - by), px, py))
        if not candidates:
            continue
        _, px, py = max(candidates)
        occupied.append((px, py))
        backdrop.append(shape(other, 'nearby'))
        direction = ('north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest')[
            round(degrees(atan2(px - x, y - py)) / 45) % 8]
        name = other['name'].title() if other['name'].isupper() else other['name']
        labels.append(f'<li><strong>{h(name)}</strong> · {direction} of campus</li>')
        marks.append(f'<g transform="translate({px:.1f} {py:.1f})"><circle r="15"/><text y="7">{len(labels)}</text></g>')
    metres = max(n for n in (1, 5, 10, 25, 50, 100, 200, 250, 500, 1000, 2000) if n * scale / 111195 <= 112)
    width = metres * scale / 111195
    title = h(guide['name']) + ' catchment'
    svg = f'''<svg class="campus-map" viewBox="0 0 480 400" role="img" aria-labelledby="area-title area-desc">
    <title id="area-title">{title} · {h(guide['layer']['edition'])}</title>
    <desc id="area-desc">North is up. The campus dot is inside the gold catchment. Numbered markers refer to the neighbouring catchments listed below.</desc>
    {''.join(backdrop)}{shape(area, 'chosen')}
    <circle class="campus" cx="{x:.1f}" cy="{y:.1f}" r="12"/>{''.join(marks)}
    <g class="reference"><path d="M454 41l-10 19 10-4 10 4Z"/><text x="454" y="35">N</text>
    <path d="M22 372v8h{width:.1f}v-8" stroke="currentColor" stroke-width="3" fill="none"/>
    <text x="{22+width/2:.1f}" y="366">≈ {metres} m</text></g></svg>'''
    key = (f'''<ol>{''.join(labels)}</ol>
        <p class="source-date">Each number marks one shared segment. Directions run from the campus to the marker.
        Only exact edge matches with room for a label are shown.</p>''' if labels else '')
    return svg, key, span


def school_index(guides):
    if not guides:
        return ''
    entries = ''.join(f'<li><a href="{key}/">{h(item["name"])}</a> · {h(item["district"])}</li>'
                      for key, item in guides.items())
    return f'<section><h2>Elementary school catchment maps</h2><ul class="campus-list">{entries}</ul></section>'


def school_page(guide, data, guides):
    district, name, number = guide['district'], guide['name'], guide['number']
    row, source, layer = guide['row'], guide['source'], guide['layer']
    board = data['districts'][district]
    title = f'{name} catchment map, {district} BC'
    description = (f'See the {name} boundary in {district}, compare nearby elementary catchments, '
                   f'check {row["details"]["School year"]} French programs and find the district address lookup.')
    svg, edges, span = area_map(guide)
    other = ''.join(f'<a href="../{key}/">{h(item["name"])} catchment</a>' for key, item in guides.items()
                    if item['district'] == district and item['number'] != number)
    advice = ('Choose your street and match the house number to the correct range in the Surrey school locator.'
              if district == 'Surrey' else
              'Start with your street name in the Vancouver school locator, then choose the block that includes your house number.')
    note = ''
    if number == '03939140' and layer['edition'] == '2026 Elementary shapefile':
        note = (f'<p class="notice">Using an older map? The <a href="{h(layer["source"])}">Vancouver School Board</a> '
                'changed the Elsie Roy boundary during its downtown review. The changes applied to kindergarten '
                'registration for 2026/27. Check your block again even if you have an earlier result.</p>')
    program = ', '.join(row['programs'])
    program_note = ('Ask the district separately about French immersion options.'
                    if row['programs'] == ['Core French'] else 'Ask the district which grades and programs are available.')
    body = f'''<article class="campus-guide">
    <div class="eyebrow"><a href="../">School catchments</a> / {h(district)}, BC</div>
    <h1>{h(name)} catchment map</h1>
    <p class="intro">{h(program)} · {h(row['details']['School year'])} · <a href="#check-block">Check your block ↓</a></p>
    <div class="campus-sheet">
      <figure>{svg}<figcaption>The dot marks {h(name)} inside its gold catchment. {span} A nearby street can fall in a different catchment. Numbers mark shared edges.
      <span>{h(board['publisher'])} · {h(layer['edition'])}</span></figcaption></figure>
      <section id="check-block"><h2>Check your block</h2><p>{advice}</p>
      <a class="button primary" href="{h(LOCATORS[district])}" referrerpolicy="no-referrer">Open {h(district)} school locator</a>
      <p>The district confirms the boundary for your school year. A map match cannot guarantee admission or a place in a program.</p>
      <a href="{h(board['registration'])}">{h(district)} registration and requirements</a>
      </section>
    </div>
    {note}
    <div class="campus-details">
      <section><h2>Neighbouring catchments</h2>{edges}
        <a href="../#lookup">Compare elementary and secondary maps</a></section>
      <section><h2>School and French programs</h2>
        <dl><dt>School year</dt><dd>{h(row['details']['School year'])}</dd>
        <dt>BC school ID</dt><dd>{h(number)}</dd>
        <dt>Program</dt><dd>{h(program)}</dd></dl>
        <p>{program_note} The BC directory omits exact grade ranges.</p>
        <a href="{h(row['record_url'])}">BC school profile</a> · <a href="../../?province=BC&amp;query={h(number)}#search">View in SchoolCompass</a>
      </section>
    </div>
    <section class="campus-sources"><h2>Sources and dates</h2>
      <ul class="sources"><li><a href="{h(layer['source'])}">{h(board['publisher'])} elementary boundaries</a>
      · {h(layer['edition'])} · checked {h(data['checked_at'][:10])} UTC. The map date describes the file. Map spans are approximate straight-line dimensions.
      Confirm effective dates with the district.</li>
      <li><a href="{h(source['page'])}">{h(source['title'])}</a>
      · {h(source['edition'])} · retrieved {h(source['retrieved_at'][:10])} UTC.
      The school point and program listing come from this edition under the {h(source['licence'])}.</li></ul>
    </section>
    <nav aria-label="More in {h(district)}">{other}<a href="../../communities/bc-{district.lower()}/">All {h(district)} schools</a>
      <a href="{h(board['locator'])}">District map guidance</a></nav></article>'''
    return title, description, body
