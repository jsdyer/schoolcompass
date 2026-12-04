from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from provincial_schools import new_brunswick, quebec, retrieve_nb


class SchoolSources(unittest.TestCase):
    def test_new_brunswick_grades_language_and_optional_fields(self):
        row = dict(strid="0012", strnm="Example", strilen="English, French Immersion",
                   strgr="Kindergarten, 1-5", strad2="NULL", point={"type":"Point","coordinates":[-66,46]})
        school, = new_brunswick([row])
        self.assertEqual(school["programs"], ["English", "French Immersion"])
        self.assertEqual(school["details"]["Mailing box"], "")
        self.assertEqual(school["details"]["Grades"], row["strgr"])
        self.assertEqual((school["lat"], school["lon"]), (46, -66))

    def test_reject_partial_new_brunswick_download(self):
        def fetch(url):
            return (b'[{"total":"2"}]' if "count" in url else b'[{}]'), {}
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            retrieve_nb({"url":"https://example.org/"}, fetch)

    def test_quebec_offices_keep_ids_and_exclude_other_centres(self):
        row = dict(TYPE_ORGNS="École", RESEAU="Public", CD_ORGNS="001231", NOM_OFFCL="École test",
                   NOM_MUNCP="Montréal", ORDRE_ENS="Primaire", ADRS_GEO_L1_GDUNO="1 rue Test",
                   NOM_ORGNS_RESP="Centre de services scolaire")
        features = [{"properties":row}, {"properties":dict(row, TYPE_ORGNS="Centre éducation aux adultes")}]
        school, = quebec(features)
        self.assertEqual(school["key"], "001231")
        self.assertEqual(school["city"], "Montréal")
        self.assertIn("office", school["details"]["Address type"])
        self.assertIsNone(school["lat"])
