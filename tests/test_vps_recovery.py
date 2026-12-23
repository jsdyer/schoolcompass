"""Only identical, complete workbook bytes can refresh the Alberta source clock."""
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from check_capture import check, load
from refresh import retain_alberta, source_summary
import vps_recovery as vps


class WorkbookProofs(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.stamp = self.now.strftime('%Y-%m-%dT%H:%M:%SZ')

    def test_collector_rejects_wrong_location_truncation_and_error_pages(self):
        fixture=BytesIO()
        with ZipFile(fixture, 'w') as z:
            z.writestr('xl/workbook.xml','Example')
            z.writestr('xl/worksheets/sheet1.xml','Example')
        body=fixture.getvalue()
        with patch.object(vps,'urlopen') as get:
            response=get.return_value.__enter__.return_value
            response.status=200
            response.url=vps.URL
            response.headers={'Content-Length':str(len(body))}
            response.read.return_value=body
            self.assertEqual(vps.collect(),{'sha256':hashlib.sha256(body).hexdigest()})
            response.url='https://example.ca/'
            with self.assertRaises(ValueError):vps.collect()
            response.url=vps.URL
            response.read.return_value=body[:-1]
            with self.assertRaises(ValueError):vps.collect()
            response.headers={}
            response.read.return_value=b'<html>Unavailable</html>'
            with self.assertRaises(ValueError):vps.collect()

    def test_newer_match_preserves_records_edition_and_other_sources(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vps,'ROOT',Path(tmp)):
            root=Path(tmp)
            for name in ('config.json','web/data/latest.json','web/data/status.json',
                         'web/data/catchments.json','web/data/catchment-status.json'):
                (root/name).parent.mkdir(parents=True,exist_ok=True)
                shutil.copy(ROOT/name,root/name)
            config,saved,status,_,_=load(root)
            source=vps.alberta(saved)
            # Make this baseline deterministic even if CI just verified the real edition.
            source['retrieved_at']=(self.now-timedelta(days=1)).isoformat()
            source.pop('independent_checked_at',None)
            source['retained']=dict(attempted_at=(self.now-timedelta(hours=1)).isoformat(),http_status=503)
            saved['checked_at']=min((s['retrieved_at'] for s in saved['sources']),key=datetime.fromisoformat)
            from refresh import write_directory
            path=root/'web/data/latest.json'
            write_directory(path,saved)
            before=path.read_bytes()
            proof={'sha256':source['sha256']}
            later=(self.now+timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
            for evidence,at in [(dict(sha256='f'*64),self.stamp),(dict(proof,arbitrary='field'),self.stamp),
                                (proof,later),(proof,'2018-01-01T00:00:00Z')]:
                with self.assertRaises(ValueError):vps.apply(evidence,at)
            self.assertEqual(path.read_bytes(),before)
            vps.apply(proof,self.stamp)
            documents=load(root)
            check(*documents)
            updated=documents[1]
            self.assertEqual(updated['records'],saved['records'])
            self.assertEqual([s for s in saved['sources'] if s['id']!='ab-schools'],
                             [s for s in updated['sources'] if s['id']!='ab-schools'])
            matched=vps.alberta(updated)
            self.assertNotIn('retained',matched)
            self.assertEqual(matched['retrieved_at'],self.stamp)
            self.assertEqual(matched['edition'],source['edition'])
            self.assertEqual(source_summary(matched)['independent_checked_at'],self.stamp)
            with self.assertRaises(ValueError):vps.apply(proof,self.stamp)
            with patch('builtins.print'), patch('refresh.datetime',wraps=datetime) as clock:
                clock.now.return_value=self.now+timedelta(hours=1)
                _,retained=retain_alberta(vps.alberta(config),updated,HTTPError(vps.URL,503,'',{},None))
            self.assertEqual(retained['retrieved_at'],self.stamp)
            self.assertEqual(retained['independent_checked_at'],self.stamp)

class DispatchTests(unittest.TestCase):
    def test_dispatch_is_bound_to_repository_bot_branch_attempt_and_window(self):
        import base64
        import gzip
        import vps_receipt

        now = datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'event.json'
            env = dict(GITHUB_REPOSITORY='jsdyer/schoolcompass', GITHUB_EVENT_NAME='workflow_dispatch',
                       GITHUB_REF='refs/heads/main', GITHUB_RUN_ATTEMPT='1', GITHUB_ACTOR=vps_receipt.ACTOR,
                       GITHUB_TRIGGERING_ACTOR=vps_receipt.ACTOR, GITHUB_EVENT_PATH=str(path))
            for age in (0, 91, -1):
                stamp = (now - timedelta(minutes=age)).strftime('%Y-%m-%dT%H:%M:%SZ')
                record = dict(v=1,repo=env['GITHUB_REPOSITORY'],checked_at=stamp,evidence={'test':1})
                payload = base64.b64encode(gzip.compress(json.dumps(record).encode())).decode()
                path.write_text(json.dumps({'inputs':{'receipt':payload}}))
                if age == 0:
                    self.assertEqual(vps_receipt.receive(env,now), (record['evidence'],stamp))
                else:
                    with self.assertRaises(ValueError):vps_receipt.receive(env,now)
                for key,bad in [('GITHUB_REPOSITORY','jsdyer/other'), ('GITHUB_REF','refs/heads/feature'),
                                ('GITHUB_ACTOR','unknown'), ('GITHUB_TRIGGERING_ACTOR','unknown'),
                                ('GITHUB_RUN_ATTEMPT','2'), ('GITHUB_EVENT_NAME','push')]:
                    with self.assertRaises(ValueError):vps_receipt.receive({**env,key:bad},now)
