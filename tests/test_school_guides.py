import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build import slug
from school_guides import campus_points, school_guides, school_page


class SchoolGuides(unittest.TestCase):
    def setUp(self):
        self.item = {'district':'Surrey', 'number':'03600001', 'name':'Park Elementary'}
        self.row = {'id':'bc-schools-03600001', 'source_id':'bc-schools', 'name':'Park Elementary',
                    'province':'BC', 'kind':'Elementary', 'community':'Surrey', 'operator':'Surrey',
                    'details':{'School number':'03600001', 'School year':'2025/2026', 'Sector':'Public School'},
                    'record_url':'https://example.test/school', 'programs':['Core French'],
                    'latitude':49.01, 'longitude':-122.99, 'address':'DO NOT COPY'}
        self.source = {'id':'bc-schools', 'retrieved_at':'2026-08-20', 'edition':'2025/2026 school year',
                       'page':'https://example.test/schools','title':'Schools','licence':'Open'}
        self.capture = {'records':[self.row], 'sources':[self.source]}
        def box(name, x, y, a, b):
            return {'name':name, 'polygons':[[[[x,y],[a,y],[a,b],[x,b],[x,y]]]]}
        self.layer = {'district':'Surrey', 'level':'Elementary', 'source':'https://example.test/map',
                      'edition':'Layer edited 2026-12-01',
                      'features':[box('PARK', -123, 49, -122.98, 49.02),
                                  box('West & North', -123.02, 49, -123, 49.02),
                                  box('Corner', -123.02, 49.02, -123, 49.04)]}
        board = {'registration':'https://example.test/register', 'locator':'https://example.test/locator',
                 'publisher':'City of Surrey'}
        self.data = {'layers':[self.layer], 'checked_at':'2026-12-20', 'examples':{}, 'districts':{'Surrey':board}}
        self.hit = {'district':'Surrey', 'level':'Elementary', 'status':'inside', 'name':'PARK'}
        self.matches = {self.row['id']:[self.hit]}

    def guides(self):
        return school_guides(self.capture, self.data, [self.item], self.matches, slug)

    def test_dated_map_has_accessible_key_no_corner_or_address(self):
        guides = self.guides()
        guide = guides['park-elementary-surrey']
        title, _, body = school_page(guide, self.data, guides)
        self.assertIn('Park Elementary', title)
        for text in ('2025/2026 school year','Layer edited 2026-12-01','Core French','role="img"',
                     'West &amp; North','west of campus','DistrictCode=BC36','query=03600001'):
            self.assertIn(text, body)
        self.assertNotIn('Corner', body)
        self.assertNotIn(self.row['address'], body)

    def test_suppresses_mismatched_and_ambiguous_maps(self):
        for field, value in [('district','Vancouver'), ('status','boundary'), ('name','PARK WEST')]:
            self.matches[self.row['id']] = [dict(self.hit, **{field:value})]
            self.assertFalse(self.guides())
        self.matches[self.row['id']] = [self.hit, dict(self.hit, name='West')]
        self.assertFalse(self.guides())
        self.matches[self.row['id']] = [self.hit]
        self.layer['features'].append(self.layer['features'][0])
        self.assertFalse(self.guides())

    def test_suppresses_missing_or_contradictory_editions(self):
        for value in ('Unknown','Layer edited 2026-12-31','Layer edited 2022-10-10'):
            self.layer['edition'] = value
            self.assertFalse(self.guides())
        self.layer['edition'] = 'Layer edited 2026-12-01'
        self.row['details']['School year'] = '2026/2027'
        self.assertFalse(self.guides())

    def test_unusable_or_unreviewed_points_are_excluded(self):
        self.assertFalse(campus_points(self.capture, []))
        self.assertEqual(campus_points(self.capture, [self.item])[self.row['id']]['point'], [-122.99,49.01])
        self.row['latitude'] = None
        self.assertFalse(campus_points(self.capture, [self.item]))
