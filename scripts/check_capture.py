"""Reconcile every directory and boundary with its dated summary before a release."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from refresh import validate, source_summary, check_nl

ROOT = Path(__file__).resolve().parents[1]


def check(config, directory, status, maps, map_status):
    records, sources = directory['records'], directory['sources']
    validate(records, sources, config)
    required = {s['id']: s for s in config['sources']}
    counts = Counter(r['source_id'] for r in records)
    if len(sources) != len(required) or set(counts) != set(required) or {s['id'] for s in sources} != set(required):
        raise ValueError('Unexpected directory coverage')
    for s in sources:
        if (s['records'] != counts[s['id']] or
                any(s.get(k) != required[s['id']].get(k) for k in ('kind','api','resource_id','page'))):
            raise ValueError('Source identity or record count mismatch')
        if not datetime.fromisoformat(s['retrieved_at']).tzinfo:
            raise ValueError('Missing source time zone')
        if 'independent_checked_at' in s and (
                s['id'] != 'ab-schools' or s['independent_checked_at'] != s['retrieved_at']
                or s['download_url'] != required[s['id']]['url']):
            raise ValueError('Invalid independent directory date')
        if s['id']=='nl-schools':
            check_nl(required[s['id']],s,[r for r in records if r['source_id']==s['id']])
        elif 'retained' in s:
            outage = s['retained']
            if (s['id'] != 'ab-schools' or outage['http_status'] != 503
                    or s['download_url'] != required[s['id']]['url']
                    or datetime.fromisoformat(outage['attempted_at']) <= datetime.fromisoformat(s['retrieved_at'])):
                raise ValueError('Invalid evidence for a retained directory')
    expected = [source_summary(s) for s in sources]
    oldest = min((s['retrieved_at'] for s in sources), key=datetime.fromisoformat)
    if (status != dict(checked_at=oldest,records=len(records),sources=expected)
            or directory['checked_at'] != oldest):
        raise ValueError('Directory summary mismatch')
    layers = maps['layers']
    keys = {(d,level) for d in ('Surrey','Vancouver') for level in ('Elementary','Secondary')}
    if len(layers) != len(keys) or {(s['district'],s['level']) for s in layers} != keys:
        raise ValueError('Boundary set mismatch')
    summaries = [dict({k:v for k,v in s.items() if k!='features'}, records=len(s['features'])) for s in layers]
    if (not all(s['records'] for s in summaries) or not datetime.fromisoformat(maps['checked_at']).tzinfo
            or map_status != dict(checked_at=maps['checked_at'], layers=summaries,
                                  records=sum(s['records'] for s in summaries))):
        raise ValueError('Boundary summary mismatch')


def load(root=ROOT):
    return [json.loads((root/path).read_text(encoding='utf-8')) for path in
            ('config.json','web/data/latest.json','web/data/status.json',
             'web/data/catchments.json','web/data/catchment-status.json')]


if __name__ == '__main__':
    files = load()
    check(*files)
    print('Verified', files[2]['records'], 'schools at', files[2]['checked_at'],
          'and', files[4]['records'], 'boundaries at', files[4]['checked_at'])
