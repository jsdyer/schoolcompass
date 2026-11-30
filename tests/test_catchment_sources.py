import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from refresh_catchments import FileLinks, normalized_row


class CatchmentSources(unittest.TestCase):
    def test_source_labels_supply_year_and_disambiguate_layers(self):
        parser = FileLinks()
        parser.feed('<a href="/west.zip">2029 Elementary</a><a href="/high.zip">2028 <b>Secondary</b></a><a href="/old.zip">previous files</a>')
        self.assertEqual(parser.files, {'Elementary':('/west.zip','2029'),'Secondary':('/high.zip','2028')})
        with self.assertRaises(ValueError):
            parser.feed('<a href="/another.zip">2029 Elementary</a>')

    def test_invalid_coordinate_and_truncated_ring_abort_download(self):
        feature = {'geometry':{'type':'Polygon','coordinates':[[[-123,49],[-123.1,49],[-123.1,49.2],[-123,49]]]},'properties':{'SchoolName':'école'}}
        self.assertEqual(normalized_row(feature,'SchoolName')['name'],'école')
        feature['geometry']['coordinates'][0][1][0] = 3
        with self.assertRaises(ValueError):
            normalized_row(feature,'SchoolName')
        feature['geometry']['coordinates'][0].pop()
        with self.assertRaises(ValueError):
            normalized_row(feature,'SchoolName')
