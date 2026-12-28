"""Recheck NLSchools after an outage without re-dating any other source."""
from datetime import datetime
from pathlib import Path

from check_capture import check, load
from refresh import retrieve, source_summary, validate, write_directory


def recheck(config, previous, status, maps, map_status):
    check(config, previous, status, maps, map_status)
    source, = (row for row in config['sources'] if row['id'] == 'nl-schools')
    saved, = (row for row in previous['sources'] if row['id'] == source['id'])
    rows, metadata = retrieve(source)
    if datetime.fromisoformat(metadata['retrieved_at']) <= datetime.fromisoformat(saved['retrieved_at']):
        raise ValueError('NLSchools check did not advance')
    prior = [r for r in previous['records'] if r['source_id'] == source['id']]
    if rows != prior:
        raise ValueError('NLSchools records changed. Review the full directory refresh.')
    sources = [dict(metadata, records=len(rows)) if s['id'] == source['id'] else s
               for s in previous['sources']]
    oldest = min((s['retrieved_at'] for s in sources), key=datetime.fromisoformat)
    result = dict(previous, sources=sources, checked_at=oldest)
    summary = dict(status, sources=[source_summary(s) for s in sources], checked_at=oldest)
    validate(result['records'], sources, config, previous)
    check(config, result, summary, maps, map_status)
    return result


if __name__ == '__main__':
    capture = recheck(*load())
    write_directory(Path(__file__).resolve().parents[1] / 'web/data/latest.json', capture)
    check(*load())
    print('All NLSchools rows matched. Oldest directory check:', capture['checked_at'])
