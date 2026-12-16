"""Tests of the check, with the holiday file in use as the good example. Run: python -m unittest"""

import copy
import json
import pathlib
import unittest

import check_holidays as check

GOOD = json.loads(pathlib.Path(__file__).with_name("holidays.json").read_text(encoding="utf-8"))


class TheCheck(unittest.TestCase):
    def setUp(self):
        self.new = copy.deepcopy(GOOD)
        self.germany = self.new["countries"]["DEU"]

    def refused(self, part):
        found = check.problems_of(self.new)
        self.assertTrue(any(part in problem for problem in found), found)

    def test_the_file_in_use_is_fine(self):
        self.assertEqual(check.problems_of(GOOD), [])
        self.assertEqual(check.problems_against(GOOD, GOOD), [])
        self.assertEqual(check.changes_between(GOOD, GOOD), ([], 0))

    def test_the_text_reads_back_the_same(self):
        self.assertEqual(json.loads(check.to_text(GOOD)), GOOD)
        tricky = {"a": [["2027-01-01", 'A "day" [x],\\ y'], ["2027-01-02", "B", "estimated"]]}
        self.assertEqual(json.loads(check.to_text(tricky)), tricky)

    def test_the_codes_are_the_iso_ones(self):
        self.assertTrue({"BGR", "BHR", "MAR", "DEU", "GBR"} <= GOOD["countries"].keys())
        self.assertFalse({"BLG", "BAH", "MOR", "DE", "UK"} & GOOD["countries"].keys())

    def test_known_days(self):
        year = GOOD["years"]["from"] + 1
        self.assertIn(f"{year}-10-03", [day[0] for day in GOOD["countries"]["DEU"]["days"]])
        self.assertIn(f"{year}-09-23", [day[0] for day in GOOD["countries"]["SAU"]["days"]])

    def test_saudi_eid_still_to_come_is_marked(self):
        coming = [
            day
            for day in GOOD["countries"]["SAU"]["days"]
            if "Eid" in day[1] and day[0] > GOOD["generatedOn"]
        ]
        self.assertTrue(coming)
        self.assertTrue(all(day[2:] == ["estimated"] for day in coming))

    def test_a_day_that_does_not_exist(self):
        self.germany["days"][0][0] = f"{GOOD['years']['from']}-02-30"
        self.refused("not a day of the calendar")

    def test_a_day_outside_the_years(self):
        self.germany["days"][-1][0] = "2099-12-26"
        self.refused("outside the years")

    def test_signs_that_do_not_belong_into_a_name(self):
        for name in ("<script>", "see https://example.org", "two\nlines", "", "x" * 121):
            self.germany["days"][0][1] = name
            self.refused("signs that do not belong")

    def test_an_unknown_mark(self):
        self.germany["days"][0].append("sure")
        self.refused("unknown mark")

    def test_doubled_days(self):
        self.germany["days"].insert(0, list(self.germany["days"][0]))
        self.refused("doubled")

    def test_a_country_without_holidays(self):
        self.germany["days"] = []
        self.refused("0 holidays")

    def test_a_wrong_head(self):
        self.new["extra"] = 1
        self.refused("head")

    def test_a_missing_country_and_state(self):
        del self.new["countries"]["QAT"]
        del self.germany["states"]["BY"]
        found = check.problems_against(GOOD, self.new)
        self.assertTrue(any("QAT" in problem for problem in found))
        self.assertTrue(any("DEU-BY" in problem for problem in found))

    def test_an_older_file(self):
        self.new["generatedOn"] = "2000-01-01"
        self.assertIn("The new file is older than the one in use.", check.problems_against(GOOD, self.new))

    def test_one_moved_day_is_normal_and_listed(self):
        self.germany["days"][1][1] = "Another name"
        lines, share = check.changes_between(GOOD, self.new)
        self.assertEqual((len(lines), share), (1, 0))
        self.assertTrue(lines[0].startswith("~ DEU "))
        self.assertEqual(check.problems_against(GOOD, self.new), [])

    def test_too_much_at_once(self):
        for country in self.new["countries"].values():
            country["days"] = country["days"][::2]
        self.assertTrue(any("changed at once" in problem for problem in check.problems_against(GOOD, self.new)))


if __name__ == "__main__":
    unittest.main()
