import json
import unittest
from datetime import date
from pathlib import Path

from real_place_demo import find_palace_alternatives, to_minutes


class PalaceAlternativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name("seoul_palaces.json")
        with path.open(encoding="utf-8-sig") as file:
            cls.places = json.load(file)

    def alternatives(self, arrival_by_id):
        return find_palace_alternatives(
            places=self.places,
            original_id="gyeongbokgung",
            visit_date=date(2026, 11, 29),
            arrival_by_id=arrival_by_id,
            stay_minutes=60,
        )

    def test_uses_alternative_palaces_own_arrival_time(self):
        result = self.alternatives({
            "gyeongbokgung": to_minutes("16:30"),
            "changgyeonggung": to_minutes("17:00"),
        })

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["place_id"], "changgyeonggung")
        self.assertEqual(result[0]["arrival"], to_minutes("17:00"))
        self.assertEqual(result[0]["departure"], to_minutes("18:00"))

    def test_no_alternative_after_last_entry(self):
        result = self.alternatives({"changgyeonggung": to_minutes("20:10")})
        self.assertEqual(result, [])

    def test_missing_arrival_is_not_guessed(self):
        result = self.alternatives({})
        self.assertEqual(result, [])