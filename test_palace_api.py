import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from palace_delay_demo import DelayReport


class PalaceApiTests(unittest.TestCase):
    def test_delayed_gyeongbokgung_visit_checks_alternative_by_date(self):
        cases = [
            ("2026-11-29", True),   # 일요일: 창경궁 관람 가능
            ("2026-11-30", False),  # 월요일: 창경궁 정기 휴궁
        ]

        with TestClient(app) as client:
            for visit_date, expect_alternative in cases:
                with self.subTest(visit_date=visit_date):
                    with patch(
                        "main.interpret_delay",
                        return_value=DelayReport(delay_minutes=60),
                    ):
                        response = client.post("/palaces/replan", json={
                            "place_id": "gyeongbokgung",
                            "visit_date": visit_date,
                            "arrival": "15:30",
                            "stay_minutes": 60,
                            "message": "60분 늦을 것 같아",
                        })

                    self.assertEqual(response.status_code, 200, response.text)
                    replan = response.json()
                    self.assertEqual(replan["status"], "unavailable")
                    self.assertEqual(replan["arrival"], 16 * 60 + 30)

                    candidate_ids = [
                        place["place_id"]
                        for place in replan["alternative_candidates"]
                    ]
                    self.assertIn("changgyeonggung", candidate_ids)

                    response = client.post("/palaces/alternatives", json={
                        "original_id": "gyeongbokgung",
                        "alternative_id": "changgyeonggung",
                        "visit_date": visit_date,
                        "arrival": "17:00",
                        "stay_minutes": 60,
                    })

                    self.assertEqual(response.status_code, 200, response.text)
                    options = response.json()["alternatives"]

                    if expect_alternative:
                        self.assertEqual(len(options), 1)
                        self.assertEqual(options[0]["place_id"], "changgyeonggung")
                        self.assertEqual(options[0]["arrival"], 17 * 60)
                        self.assertEqual(options[0]["departure"], 18 * 60)
                    else:
                        self.assertEqual(options, [])