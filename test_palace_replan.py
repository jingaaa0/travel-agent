import unittest
from datetime import date

from real_place_demo import replan_palace_visit, to_minutes


class PalaceDelayTests(unittest.TestCase):
    def setUp(self):
        self.place = {
            "regular_hours": {
                "months": [11],
                "closed_weekday": 0,
                "opens": "09:00",
                "last_entry": "20:00",
                "closes": "21:00",
            }
        }
        self.visit_date = date(2026, 11, 29)

    def replan(self, delay, stay):
        return replan_palace_visit(
            place=self.place,
            visit_date=self.visit_date,
            planned_arrival=to_minutes("19:30"),
            delay_minutes=delay,
            stay_minutes=stay,
        )

    def test_delay_still_allows_full_visit(self):
        result = self.replan(delay=20, stay=60)
        self.assertEqual(result["status"], "as_planned")
        self.assertEqual(result["departure"], to_minutes("20:50"))

    def test_offers_shorter_visit_before_closing(self):
        result = self.replan(delay=20, stay=80)
        self.assertEqual(result["status"], "shorten_visit")
        self.assertEqual(result["max_stay_minutes"], 70)
        self.assertEqual(result["shortfall_minutes"], 10)

    def test_arrival_after_last_entry_is_unavailable(self):
        result = self.replan(delay=40, stay=60)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["arrival"], to_minutes("20:10"))