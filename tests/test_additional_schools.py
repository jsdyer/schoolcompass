import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from additional_schools import manitoba_names, manitoba_profile, rotate_profiles, manitoba, newfoundland, francophone, saskatchewan


def profile(key):
    return (f'<div class="sc_name">École Nord&nbsp;#{key}</div><div>Box 1<br />Winnipeg, Manitoba<br />R1A 2B3<br />'
            '<strong>Phone:</strong> 555<br /><strong>Grades:</strong> K to 8<br /><strong>Program:</strong> English, Early Immersion</div>'
            '<div class="sc_div">Division A</div>').encode('cp1252')


class Directories(unittest.TestCase):
    def test_manitoba_index_and_rotation(self):
        index='Your search yielded 1 result(s).<a href="school?action=singleschool&name=7">École Nord #7</a>'
        self.assertEqual(manitoba_names(index.encode('cp1252')),{'7':'École Nord'})
        with self.assertRaises(ValueError):
            manitoba_names(index.replace('1 result','2 result').encode('cp1252'))
        with self.assertRaises(ValueError):
            manitoba_profile(profile('8'),'7','2026-01-01')
        calls=[]
        def fetch(url):
            key=url.split('=')[-1]
            calls.append(key)
            return profile(key),{}
        names=dict.fromkeys('1234','École Nord')
        saved={k:manitoba_profile(profile(k),k,'2026-01-0'+k) for k in '1235'}
        saved['3']['name']='Old name'
        result=rotate_profiles(names,saved,1,fetch,lambda _:None)
        self.assertEqual(calls,['3','4','1'])
        self.assertEqual(set(result),set(names))
        self.assertEqual(result['2']['checked'],'2026-01-02')
        row=next(manitoba(names,result))
        self.assertEqual((row['city'],row['postal'],row['details']['Grades']),('Winnipeg','R1A 2B3','K to 8'))
        self.assertIn('Early Immersion',row['programs'])

    def test_manitoba_empty_anchor_does_not_split_an_id_or_title(self):
        index = (b'Your search yielded 1 result(s).'
                 b'<a href="school?action=singleschool&name=1516">Cynthia Nepinak Memorial School #1516</a>')
        marker = b'<a href="/40x-page.html"> </a>'
        for pos in range(len(index) + 1):
            with self.subTest(pos=pos):
                self.assertEqual(manitoba_names(index[:pos] + marker + index[pos:]),
                                 {'1516': 'Cynthia Nepinak Memorial School'})
        for broken in (index.replace(b'#1516', b'#1517'),
                       index.replace(b'Memorial', b'Mem<a href="/40x-page.html">X</a>orial'),
                       index.replace(b'1 result', b'2 result')):
            with self.assertRaises(ValueError):
                manitoba_names(marker + broken)
        raw = profile('7')
        expected = manitoba_profile(raw, '7', '2026-12-16')
        for pos in range(len(raw) + 1):
            with self.subTest(pos=pos):
                self.assertEqual(manitoba_profile(raw[:pos] + marker + raw[pos:], '7', '2026-12-16'), expected)

    def test_saskatchewan_mailing_scope(self):
        r={'School Name':'School','School Number':'010','Mailing Province State':'SK','School Inactive Date':'',
           'Mailing Municipality':'MOOSE JAW','Mailing Address Line':'Box 1','Mailing Postal Code':'','School Primary Phone #':'',
           'Current Principal':'Private name','School Primary Email':'omit@example.org'}
        rows=list(saskatchewan([r,r|{'School Inactive Date':'1-Jan-21'},r|{'Mailing Province State':'AB'}]))
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['key'],rows[0]['city']),('010','Moose Jaw'))
        self.assertNotIn('Private name',str(rows))
        self.assertNotIn('example.org',str(rows))

    def test_nl_directory_uses_department_id_and_separate_profile_link(self):
        cells=['<a href="schoolprofile.jsp?id=999">Bay School</a>','12','OPEN','K-6','FOS','Box 1',
               '<a href="/maps/place/Bay">Bay</a>','A1A 1A1','','','','']
        raw=('<tr>'+''.join('<td>'+x+'</td>' for x in cells)+'</tr>').encode()
        row=next(newfoundland(raw))
        self.assertEqual(row['key'],'12')
        self.assertTrue(row['url'].endswith('=999'))
        self.assertNotIn('OPEN',str(row))
        with self.assertRaises(ValueError):list(newfoundland(raw.replace(b'<td>12</td>',b'')))

    def test_french_board_retains_french_location_and_links(self):
        raw=('''<h3 class="ekit-hotspot-title">École Nord</h3><div><p>Saint-Jean</p><p>M-4e</p></div>
        <h3 class="elementor-heading-title elementor-size-default">École Nord</h3><a href="https://csfp.nl.ca/nord/">Site web</a>''').encode()
        row,=francophone(raw)
        self.assertEqual(row['city'],"St. John's")
        self.assertIn('Saint-Jean',row['aliases'])
        self.assertEqual(row['url'],'https://csfp.nl.ca/nord/')
        with self.assertRaises(ValueError):list(francophone(raw.replace(b'/nord/',b'/wrong/link/')))

    def test_french_board_alternate_must_be_the_same_complete_published_page(self):
        import hashlib, json
        from unittest.mock import patch
        from refresh import retrieve, BOARD_PAGE
        source = dict(id='nl-fr-schools',kind='fr_school',minimum=2,url='https://csfp.nl.ca/nos-ecoles/')
        one = ('<h3 class="ekit-hotspot-title">École Nord</h3><div><p>Saint-Jean</p><p>M-4e</p></div>'
               '<h3 class="elementor-heading-title elementor-size-default">École Nord</h3><a href="https://csfp.nl.ca/nord/">Site web</a>')
        full = one + one.replace('Nord','Sud').replace('/nord/','/sud/')
        doc = dict(id=4859,link=source['url'],slug='nos-ecoles',type='page',status='publish',
                   content=dict(protected=False,rendered=full))
        alternate = json.dumps(doc).encode()
        # Capture simulated warnings so only real download problems annotate the CI run.
        warning = self.enterContext(patch('refresh.print'))
        with patch('refresh.fetch', return_value=(full.encode(),{})) as get:
            expected,meta = retrieve(source)
            get.assert_called_once_with(source['url'])
            warning.assert_not_called()
            self.assertEqual(meta['download_url'],source['url'])
        for missing in [(b'<html></html>',{}), (one.encode(),{}), TimeoutError()]:
            warning.reset_mock()
            with patch('refresh.fetch',side_effect=[missing,(alternate,{})]):
                rows,meta=retrieve(source)
                self.assertEqual(rows,expected)
                warning.assert_called_once()
                self.assertTrue(warning.call_args.args[0].startswith('::warning::'))
                self.assertEqual(meta['download_url'],BOARD_PAGE)
                self.assertEqual(meta['sha256'],hashlib.sha256(alternate).hexdigest())
        for change in [dict(id=4),dict(status='draft'),dict(link='https://example.org/'),
                       dict(content=dict(protected=True,rendered=full)),
                       dict(content=dict(protected=False,rendered=one)),
                       dict(content=dict(protected=False,rendered=one+one)),
                       dict(content=dict(protected=False,rendered=full.replace('M-4e','')))]:
            bad=json.dumps(doc|change).encode()
            with patch('refresh.fetch',side_effect=[(b'',{}),(bad,{})]), self.assertRaises(ValueError):
                retrieve(source)

    def test_tls_retry_is_scoped_and_rejects_unreviewed_issuer(self):
        import io,ssl
        from unittest.mock import patch
        from urllib.error import URLError
        from urllib.request import Request
        from refresh import open_directory
        failure=ssl.SSLCertVerificationError('missing issuer')
        failure.verify_code=20
        with patch('refresh.urlopen',side_effect=[URLError(failure),io.BytesIO(b'unknown certificate')]):
            with self.assertRaisesRegex(ValueError,'intermediate certificate'):
                open_directory(Request('https://nlschools.ca/schools/schooldirectory.jsp'))
        for host,code in [('example.org',20),('nlschools.ca',10),('nlschools.ca',62)]:
            failure.verify_code=code
            with patch('refresh.urlopen',side_effect=URLError(failure)) as opener:
                with self.assertRaises(URLError):open_directory(Request('https://'+host+'/'))
                self.assertEqual(opener.call_count,1)
