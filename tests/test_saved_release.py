from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_capture import check, load


class SavedRelease(unittest.TestCase):
    def test_saved_release_and_cross_source_substitution(self):
        files = load()
        check(*files)
        files[1]['records'][0]['source_id'] = files[1]['records'][-1]['source_id']
        with self.assertRaises(ValueError):
            check(*files)

    def test_source_and_layer_identity(self):
        files = load()
        files[0]['sources'][0]['resource_id'] = 'changed'
        with self.assertRaises(ValueError):
            check(*files)
        files = load()
        files[3]['layers'][-1] = files[3]['layers'][0]
        with self.assertRaises(ValueError):
            check(*files)

    def test_release_cannot_claim_a_new_check(self):
        files = load()
        files[2]['checked_at'] = '2030-01-01T00:00:00+00:00'
        with self.assertRaises(ValueError):
            check(*files)
