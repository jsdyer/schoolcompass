import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provincial_schools import alberta, nova_scotia, prince_edward_island, retrieve_nova_scotia, retrieve_pei


class ProvincialSchools(unittest.TestCase):
    def test_alberta_flags_and_missing_school_address(self):
        row = {"School Code": "0099", "School Name": "Test", "School City": "", "School Address1": "",
               "School Address2": "", "School Postal Code": "", "School Phone": "", "School Website": "",
               "Authority Website": "", "Authority Code": "01", "Authority Name": "Division",
               "Authority Type": "Public", "ECSTaught": "N", "Elementary Taught": "N",
               "Junior High Taught": "N", "Senior High Taught": "N", "Extract Date": "46343",
               "Supervises Home Education": "N", "Offers Shared Responsibility": "N",
               "Offers Online Learning": "N", "Offers Outreach": "N"}
        self.assertEqual(list(alberta([row])), [])
        school, = alberta([dict(row, **{"Junior High Taught": "Y", "Offers Online Learning": "Y"})])
        self.assertEqual((school["key"], school["kind"], school["city"]), ("0099", "Junior high", ""))
        self.assertEqual(school["programs"], ["Online learning"])
        self.assertEqual(school["details"]["Source extract date"], "2026-11-17")

    def test_directory_fields_keep_missing_coordinates_and_source_grades(self):
        row = {"school_code": "1109", "school_name": "Test", "year": "2025-2026", "board_name": "RCE",
               "start_grade": "10", "end_grade": "RG", "mail_address_line_1": "Mailbox"}
        school, = nova_scotia([row])
        self.assertIsNone(school["lat"])
        self.assertIsNone(school["address"])
        self.assertEqual(school["details"]["Grades (publisher codes)"], "10 – RG")
        pei, = prince_edward_island([{"attributes": {"Code": 320, "Name": "Example",
            "Address": "49 Longworth Avenue, Charlottetown, PE C1A 5A6", "Latitude": 46, "Longitude": -63}}])
        self.assertEqual((pei["city"], pei["postal"]), ("Charlottetown", "C1A 5A6"))
        self.assertNotIn("programs", pei)

    def test_source_count_mismatch_stops_capture(self):
        def fake(values):
            replies = iter(values)
            return lambda _: (json.dumps(next(replies)).encode(), {})
        with self.assertRaisesRegex(ValueError, "Incomplete Nova Scotia"):
            retrieve_nova_scotia({"url": "index"}, fake([[{"year": "2026-2027", "total": "2"}], []]))
        with self.assertRaisesRegex(ValueError, "Incomplete PEI"):
            retrieve_pei({"url": "table"}, fake([{}, {"count": 50}, {"features": [], "exceededTransferLimit": True}]))
