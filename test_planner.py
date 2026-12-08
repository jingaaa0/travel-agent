import unittest

from planner import evaluate_visit, plan_remaining_visits


class VisitPlanningTests(unittest.TestCase):
    def bookstore_visit(self, current_time, minimum_stay):
        return evaluate_visit(
            current_time=current_time,
            reservation_time=18 * 60,
            travel_to_place=15,
            travel_to_reservation=20,
            preferred_stay=45,
            minimum_stay=minimum_stay,
        )

    def test_original_plan_keeps_preferred_stay(self):
        result = self.bookstore_visit(16 * 60 + 30, minimum_stay=15)
        self.assertTrue(result["feasible"])
        self.assertEqual(result["max_stay_minutes"], 55)
        self.assertEqual(result["planned_stay_minutes"], 45)

    def test_delay_shortens_stay_to_exact_minimum(self):
        result = self.bookstore_visit(17 * 60 + 10, minimum_stay=15)
        self.assertTrue(result["feasible"])
        self.assertEqual(result["planned_stay_minutes"], 15)
        self.assertEqual(result["shortfall_minutes"], 0)

    def test_visit_is_rejected_when_five_minutes_short(self):
        result = self.bookstore_visit(17 * 60 + 10, minimum_stay=20)
        self.assertFalse(result["feasible"])
        self.assertEqual(result["planned_stay_minutes"], 0)
        self.assertEqual(result["shortfall_minutes"], 5)



class RemainingVisitsTests(unittest.TestCase):
    def setUp(self):
        self.stops = [
            {"name": "서점", "travel_minutes": 15, "stay_minutes": 30, "minimum_stay": 15},
            {"name": "카페", "travel_minutes": 10, "stay_minutes": 30, "minimum_stay": 10},
        ]

    def test_exactly_enough_time_for_both_visits(self):
        result = plan_remaining_visits(
            current_time=14 * 60 + 50,
            stops=self.stops,
            reservation_time=16 * 60,
            final_travel=20,
        )

        self.assertTrue(result["feasible"])
        self.assertEqual(len(result["visits"]), 2)

        last_visit = result["visits"][-1]
        restaurant_arrival = last_visit["departure"] + 20
        self.assertEqual(restaurant_arrival, 16 * 60)

    def test_one_minute_late_reports_shortfall(self):
        result = plan_remaining_visits(
            current_time=14 * 60 + 51,
            stops=self.stops,
            reservation_time=16 * 60,
            final_travel=20,
        )

        self.assertFalse(result["feasible"])
        self.assertEqual(result["shortfall_minutes"], 1)
        self.assertEqual(result["visits"], [])