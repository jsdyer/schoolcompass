"""Compare a fresh Alberta workbook download with the already validated edition."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://education.alberta.ca/media/1626669/authority_and_school.xlsx'
MAX_BYTES = 150_000_000


def alberta(config):
    source, = (s for s in config['sources'] if s['id'] == 'ab-schools')
    if source['kind'] != 'ab_school' or source['url'] != URL:
        raise ValueError('Review the Alberta workbook location')
    return source


def collect():
    source = alberta(json.loads((ROOT/'config.json').read_text()))
    request = Request(source['url'], headers={'User-Agent':'CoolCode School Compass (+https://coolcode.ca/schoolcompass/)'})
    with urlopen(request, timeout=60) as response:
        if response.status != 200 or response.url != URL:
            raise ValueError('Unexpected Alberta workbook response')
        length = response.headers.get('Content-Length')
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES or (length is not None and int(length) != len(body)):
            raise ValueError('Alberta workbook download size mismatch')
    if not body.startswith(b'PK\x03\x04'):
        raise ValueError('Expected an Excel workbook')
    # Inspect the package directory only. An edition change requires the
    # regular import and review. No workbook content is sent to GitHub.
    with ZipFile(BytesIO(body)) as workbook:
        if not {'xl/workbook.xml', 'xl/worksheets/sheet1.xml'} <= set(workbook.namelist()):
            raise ValueError('Unrecognized Alberta workbook layout')
    return {'sha256': sha256(body).hexdigest()}


def apply(evidence, checked_at):
    from check_capture import check, load
    from refresh import source_summary, write_directory

    if (not isinstance(evidence, dict) or set(evidence) != {'sha256'}
            or not isinstance(evidence['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', evidence['sha256'])):
        raise ValueError('Expected one Alberta workbook digest')
    now = datetime.now(timezone.utc)
    if not isinstance(checked_at, str):
        raise ValueError('Invalid check time')
    at = datetime.strptime(checked_at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    if at.strftime('%Y-%m-%dT%H:%M:%SZ') != checked_at or not now - timedelta(minutes=90) <= at <= now:
        raise ValueError('Alberta check outside the receipt window')
    config, directory, status, maps, map_status = load(ROOT)
    check(config, directory, status, maps, map_status)
    source = alberta(directory)
    settings = alberta(config)
    if (source['sha256'] != evidence['sha256'] or source['download_url'] != URL
            or any(source.get(k) != v for k, v in settings.items() if k != 'minimum')):
        raise ValueError('Alberta workbook changed. Review and import the new edition separately.')
    if at <= datetime.fromisoformat(source['retrieved_at']):
        raise ValueError('Alberta receipt does not advance the last successful retrieval')
    source.update(retrieved_at=checked_at, independent_checked_at=checked_at)
    if 'retained' in source and datetime.fromisoformat(source['retained']['attempted_at']) <= at:
        del source['retained']
    directory['checked_at'] = min((s['retrieved_at'] for s in directory['sources']), key=datetime.fromisoformat)
    status.update(checked_at=directory['checked_at'], sources=[source_summary(s) for s in directory['sources']])
    check(config, directory, status, maps, map_status)
    write_directory(ROOT/'web/data/latest.json', directory)
    print('Confirmed unchanged Alberta workbook', source['records'], 'teaching records')
