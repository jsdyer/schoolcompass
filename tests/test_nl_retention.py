"""An unavailable NLSchools listing must not invent a new capture date."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_capture import check, load
from refresh import NL_URL, check_nl, fetch, nl_seal, retain_nl, retrieve, source_summary
from build import retention_notice


class NewfoundlandRetention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,cls.data,cls.status,cls.layers,cls.map_status=load()
        cls.configured=next(s for s in cls.config['sources'] if s['id']=='nl-schools')
        cls.saved=next(s for s in cls.data['sources'] if s['id']=='nl-schools')
        cls.rows=[r for r in cls.data['records'] if r['source_id']=='nl-schools']

    def test_preserve_original_rows_clocks_and_warning_through_repeated_timeouts(self):
        previous=self.data
        for error in (TimeoutError(),URLError(TimeoutError())):
            rows,meta=retain_nl(self.configured,previous,error)
            self.assertEqual(rows,self.rows)
            self.assertEqual(meta['sha256'],self.saved['sha256'])
            self.assertEqual(meta['retrieved_at'],self.saved['retrieved_at'])
            self.assertEqual(meta['retained']['reason'],'timeout')
            self.assertIn(meta['retrieved_at'][:10],retention_notice(meta))
            previous=dict(previous,sources=[meta if s['id']==meta['id'] else s for s in self.data['sources']])
            status=dict(self.status,sources=[source_summary(s) for s in previous['sources']])
            check(self.config,previous,status,self.layers,self.map_status)
            del next(s for s in status['sources'] if s['id']==meta['id'])['retained']
            with self.assertRaises(ValueError):
                check(self.config,previous,status,self.layers,self.map_status)

    def test_reject_non_timeouts_other_sources_and_missing_history(self):
        for error in [ValueError('parser'),URLError('timeout'),URLError(ConnectionError()),
                      HTTPError(NL_URL,503,'Unavailable',{},None)]:
            with self.assertRaises(type(error)):
                retain_nl(self.configured,self.data,error)
        for changes in [dict(id='nl-fr-schools'),dict(kind='fr_school'),dict(url='https://example.org/')]:
            with self.assertRaises(TimeoutError):
                retain_nl(dict(self.configured,**changes),self.data,TimeoutError())
        with self.assertRaises(TimeoutError):
            retain_nl(self.configured,None,TimeoutError())

    def test_reject_modified_snapshot_even_if_count_was_adjusted(self):
        for change in [dict(sha256='f'*64),dict(records=len(self.rows)-1),dict(download_url='https://example.org/'),
                       dict(edition='new'),dict(retrieved_at='2026-12-01'),dict(retrieved_at='2099-01-01T00:00:00Z'),
                       dict(archive_sha256='0'*64),dict(retained={'attempted_at':self.saved['retrieved_at'],'reason':'timeout'}),
                       dict(retained={'attempted_at':'2099-01-01T00:00:00Z','reason':'timeout'}),
                       dict(retained={'attempted_at':self.saved['retrieved_at'],'http_status':503})]:
            with self.assertRaises(ValueError):
                check_nl(self.configured,dict(self.saved,**change),self.rows)
        for key,val in [('province','ON'),('id','nl-schools-0'),('record_url','https://example.org'),('name','changed')]:
            rows=[dict(self.rows[0],**{key:val}),*self.rows[1:]]
            with self.assertRaises(ValueError):
                check_nl(self.configured,self.saved,rows)
        missing=self.rows[:-1]
        with self.assertRaises(ValueError):
            check_nl(self.configured,dict(self.saved,records=len(missing)),missing)

    def test_successful_retrieval_seals_all_rows_without_any_warning(self):
        with patch('refresh.fetch',return_value=(b'source',{})),patch('refresh.parse',return_value=self.rows):
            rows,meta=retrieve(self.configured)
        self.assertNotIn('retained',meta)
        self.assertEqual(meta['archive_sha256'],nl_seal(meta,rows))
        check_nl(self.configured,dict(meta,records=len(rows)),rows)

    @patch('refresh.time.sleep')
    def test_a_last_timeout_cannot_hide_a_prior_invalid_response(self,sleep):
        with patch('refresh.open_directory',side_effect=[ValueError('bad certificate'),TimeoutError(),TimeoutError()]):
            with self.assertRaisesRegex(ValueError,'bad certificate'):
                fetch(NL_URL)
        with patch('refresh.open_directory',side_effect=URLError(TimeoutError())) as read:
            with self.assertRaises(URLError):
                fetch(NL_URL)
            self.assertEqual(read.call_count,3)


class SingleDirectoryRecovery(unittest.TestCase):
    def test_equal_directory_updates_only_nlschools_and_rejects_a_changed_row(self):
        from recheck_nl import recheck
        files = load()
        previous = files[1]
        saved = next(s for s in previous['sources'] if s['id']=='nl-schools')
        rows = [r for r in previous['records'] if r['source_id']==saved['id']]
        with patch('recheck_nl.retrieve', return_value=(rows, saved)):
            with self.assertRaisesRegex(ValueError, 'did not advance'):
                recheck(*files)
        with patch('refresh.fetch', return_value=(b'test', {})), patch('refresh.parse', return_value=rows):
            result = recheck(*files)
            self.assertEqual(result['records'], previous['records'])
            for before, after in zip(previous['sources'], result['sources']):
                if before['id']=='nl-schools':
                    self.assertNotIn('retained', after)
                    self.assertGreater(after['retrieved_at'], before['retrieved_at'])
                else:
                    self.assertEqual(before, after)
        changed = [dict(rows[0],name='Changed'), *rows[1:]]
        with patch('refresh.fetch',return_value=(b'changed', {})), patch('refresh.parse',return_value=changed):
            with self.assertRaisesRegex(ValueError, 'records changed'):
                recheck(*files)
