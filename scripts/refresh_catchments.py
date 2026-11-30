"""Collect complete official catchments and reproject the VSB GIS files to WGS84."""
import concurrent.futures
import json
import math
import os
import re
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'web/data'
LEVELS = ('Elementary', 'Secondary')


def download(url):
    req = Request(url, headers={'User-Agent': 'SchoolCompass (https://coolcode.ca/schoolcompass/)'})
    with urlopen(req, timeout=45) as response:
        return response.read()


class FileLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href, self.label, self.files = '', '', {}

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href', '')
            self.label = ''

    def handle_data(self, data):
        if self.href:
            self.label += data

    def handle_endtag(self, tag):
        if tag == 'a' and self.href:
            match = re.fullmatch(r'(20\d\d)\s+(Elementary|Secondary)', self.label.strip(), re.I)
            if match and self.href.lower().endswith('.zip'):
                level = match[2].title()
                if level in self.files:
                    raise ValueError('Ambiguous VSB source for ' + level)
                self.files[level] = (self.href, match[1])
            self.href = ''


def normalized_row(feature, field):
    geom = feature['geometry']
    points = geom['coordinates']
    if geom['type'] == 'Polygon':
        points = [points]
    elif geom['type'] != 'MultiPolygon':
        raise ValueError('Expected Polygon or MultiPolygon')
    if not points or any(not poly for poly in points):
        raise ValueError('Missing polygon')
    result = []
    for polygon in points:
        rings = []
        for ring in polygon:
            if len(ring) < 4 or ring[0][:2] != ring[-1][:2]:
                raise ValueError('Invalid polygon ring')
            coords = []
            for lon, lat, *_ in ring:
                if not (math.isfinite(lon) and math.isfinite(lat) and -124 < lon < -122 and 48.9 < lat < 49.6):
                    raise ValueError('Unexpected district coordinates')
                coords.append([round(lon, 7), round(lat, 7)])
            rings.append(coords)
        result.append(rings)
    name = feature['properties'][field]
    if not isinstance(name, str) or not name.strip():
        raise ValueError('Missing published school name')
    return {'name': name.strip(), 'polygons': result}


def surrey(config, level):
    url = config['surrey_service'] + level + '%20School%20Catchments/FeatureServer/0'
    metadata = json.loads(download(url + '?f=json'))
    query = url + '/query?'
    ids = json.loads(download(query + urlencode({'where':'1=1', 'returnIdsOnly':'true', 'f':'json'})))['objectIds']
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Invalid ArcGIS object identifiers')
    features = []
    for start in range(0, len(ids), 100):
        params = {'f':'geojson','outFields':'OBJECTID,SCHOOL_NAME','outSR':'4326',
                  'objectIds':','.join(str(n) for n in ids[start:start + 100])}
        features.extend(json.loads(download(query + urlencode(params)))['features'])
    if sorted(f['properties']['OBJECTID'] for f in features) != sorted(ids):
        raise ValueError('Incomplete Surrey download')
    edited = metadata['editingInfo']['dataLastEditDate']
    date = datetime.fromtimestamp(edited / 1000, timezone.utc).date().isoformat()
    return {'district':'Surrey','level':level,'source':url,'edition':'Layer edited ' + date,
            'features':[normalized_row(f, 'SCHOOL_NAME') for f in features]}


def vancouver(config, level, files):
    url, year = files[level]
    url = urljoin(config['vancouver_page'], url)
    if urlsplit(url).hostname not in ('media.vsb.bc.ca', 'www.vsb.bc.ca', 'vsb.bc.ca') or urlsplit(url).scheme != 'https':
        raise ValueError('Review changed VSB download host')
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'published.zip'
        archive.write_bytes(download(url))
        with zipfile.ZipFile(archive) as zipped:
            shape, = [n for n in zipped.namelist() if n.lower().endswith('.shp') and not n.startswith('__MACOSX/')]
        projected = subprocess.check_output(['ogr2ogr','-f','GeoJSON','/vsistdout/',
                    '/vsizip/' + str(archive) + '/' + shape,'-t_srs','EPSG:4326'])
    features = json.loads(projected)['features']
    return {'district':'Vancouver','level':level,'source':config['vancouver_page'],'download':url,
            'edition':year + ' ' + level + ' shapefile','features':[normalized_row(f,'SchoolName') for f in features]}


def refresh():
    config = json.loads((ROOT / 'catchments.json').read_text())
    links = FileLinks()
    links.feed(download(config['vancouver_page']).decode())
    if set(links.files) != set(LEVELS):
        raise ValueError('Review VSB shapefile links and published edition')
    path = DATA / 'catchments.json'
    old = json.loads(path.read_text())['layers'] if path.exists() else []
    prior = {(x['district'],x['level']):len(x['features']) for x in old}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(surrey, config, level) for level in LEVELS]
        jobs += [pool.submit(vancouver, config, level, links.files) for level in LEVELS]
        layers = [job.result() for job in jobs]
    for layer in layers:
        key = (layer['district'], layer['level'])
        if len(layer['features']) < max(1, prior.get(key,0)*0.85):
            raise ValueError('Unexpected catchment coverage loss: ' + str(key))
        layer['features'].sort(key=lambda f:f['name'].casefold())
    stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    bundle = {'checked_at':stamp,'districts':config['districts'],'examples':config['examples'],'layers':layers}
    summary = {'checked_at':stamp,'records':sum(len(layer['features']) for layer in layers),
               'layers':[{k:v for k,v in layer.items() if k!='features'} | {'records':len(layer['features'])} for layer in layers]}
    # Validate all four layers before replacing either capture. A failed job never publishes.
    for target, data in [(path,bundle),(DATA/'catchment-status.json',summary)]:
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False, separators=(',',':'))+'\n')
        os.replace(temp,target)
    print(stamp, 'verified', summary['records'], 'published boundary records')


if __name__ == '__main__':
    refresh()
