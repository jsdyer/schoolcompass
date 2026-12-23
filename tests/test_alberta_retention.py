"""An outage cannot turn a previous Alberta capture into a new observation."""
from pathlib import Path
import sys
import unittest
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_capture import check, load
from refresh import retain_alberta, source_summary
from build import retention_notice


class AlbertaRetention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config, cls.data, cls.status, cls.layers, cls.map_status = load()
        cls.ab = next(s for s in cls.config['sources'] if s['id']=='ab-schools')
        cls.saved = next(s for s in cls.data['sources'] if s['id']==cls.ab['id'])
        cls.rows = [r for r in cls.data['records'] if r['source_id']==cls.ab['id']]

    def error(self,code=503):
        return HTTPError(self.ab['url'],code,'Unavailable',{},None)

    def test_outage_keeps_complete_source_and_original_clock(self):
        rows, meta = retain_alberta(self.ab,self.data,self.error())
        self.assertEqual(rows,self.rows)
        self.assertEqual(meta['retrieved_at'],self.saved['retrieved_at'])
        self.assertEqual(meta['sha256'],self.saved['sha256'])
        self.assertIn(self.saved['retrieved_at'][:10],retention_notice(meta))
        self.assertEqual(retention_notice({}),'')
        data=dict(self.data,sources=[meta if s['id']==meta['id'] else s for s in self.data['sources']])
        status=dict(self.status,sources=[source_summary(s) for s in data['sources']])
        check(self.config,data,status,self.layers,self.map_status)
        source=next(s for s in status['sources'] if s['id']==meta['id'])
        del source['retained']
        with self.assertRaises(ValueError):
            check(self.config,data,status,self.layers,self.map_status)

    def test_no_fallback_for_other_sources_or_responses(self):
        for source,code in ((self.ab,403),(self.ab,404),(dict(self.ab,url='https://example.com/'),503),
                            (dict(self.ab,id='different'),503)):
            with self.assertRaises(HTTPError):
                retain_alberta(source,self.data,self.error(code))
        with self.assertRaises(HTTPError):
            retain_alberta(self.ab,None,self.error())

    def test_rejects_incomplete_and_mismatched_editions(self):
        for override in (dict(edition='Different edition'),dict(records=len(self.rows)+1),
                         dict(sha256=''),dict(licence='Other licence')):
            previous=dict(sources=[dict(self.saved,**override)],records=self.rows)
            with self.assertRaises(ValueError):
                retain_alberta(self.ab,previous,self.error())
