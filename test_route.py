import unittest

from planner import choose_visit_order, create_initial_itinerary, replan_after_visit


class VisitOrderTests(unittest.TestCase):
    def test_selects_shorter_route_even_when_listed_second(self):
        travel_times = {
            ("station", "bookstore"): 10,
            ("station", "gallery"): 25,
            ("bookstore", "gallery"): 15,
            ("gallery", "bookstore"): 15,
            ("gallery", "restaurant"): 10,
            ("bookstore", "restaurant"): 20,
        }

        result = choose_visit_order(
            start_id="station",
            place_ids=["gallery", "bookstore"],
            end_id="restaurant",
            travel_times=travel_times,
        )

        self.assertEqual(result["place_ids"], ["bookstore", "gallery"])
        self.assertEqual(result["travel_minutes"], 35)

class InitialItineraryTests(unittest.TestCase):
    def make_plan(self, reservation_time):
        places = [
            {"id": "gallery", "name": "전시관", "stay_minutes": 40, "minimum_stay": 25},
            {"id": "bookstore", "name": "서점", "stay_minutes": 30, "minimum_stay": 15},
        ]
        travel_times = {
            ("station", "bookstore"): 10,
            ("station", "gallery"): 25,
            ("bookstore", "gallery"): 15,
            ("gallery", "bookstore"): 15,
            ("gallery", "restaurant"): 10,
            ("bookstore", "restaurant"): 20,
        }
        return create_initial_itinerary(
            start_id="station",
            start_time=13 * 60,
            places=places,
            end_id="restaurant",
            reservation_time=reservation_time,
            travel_times=travel_times,
        )

    def test_creates_timetable_in_selected_order(self):
        plan = self.make_plan(reservation_time=14 * 60 + 30)

        self.assertTrue(plan["feasible"])
        self.assertEqual(plan["visits"], [
            {"id": "bookstore", "name": "서점", "arrival": 790, "departure": 820},
            {"id": "gallery", "name": "전시관", "arrival": 835, "departure": 860},
        ])

    def test_reports_when_even_minimum_stays_do_not_fit(self):
        plan = self.make_plan(reservation_time=14 * 60 + 14)

        self.assertFalse(plan["feasible"])
        self.assertEqual(plan["shortfall_minutes"], 1)
        self.assertEqual(plan["visits"], [])

class ReplanAfterVisitTests(unittest.TestCase):
    def setUp(self):
        self.places = [
            {"id": "gallery", "name": "전시관", "stay_minutes": 40, "minimum_stay": 25},
            {"id": "bookstore", "name": "서점", "stay_minutes": 30, "minimum_stay": 15},
        ]
        self.travel_times = {
            ("station", "bookstore"): 10,
            ("station", "gallery"): 25,
            ("bookstore", "gallery"): 15,
            ("gallery", "bookstore"): 15,
            ("gallery", "restaurant"): 10,
            ("bookstore", "restaurant"): 20,
        }
        plan = create_initial_itinerary(
            start_id="station",
            start_time=13 * 60,
            places=self.places,
            end_id="restaurant",
            reservation_time=14 * 60 + 30,
            travel_times=self.travel_times,
        )
        self.original_visits = plan["visits"]

    def replan(self, hour, minute):
        return replan_after_visit(
            original_visits=self.original_visits,
            completed_id="bookstore",
            actual_departure=hour * 60 + minute,
            places=self.places,
            end_id="restaurant",
            reservation_time=14 * 60 + 30,
            travel_times=self.travel_times,
        )

    def test_on_time_departure_keeps_only_gallery(self):
        result = self.replan(13, 40)

        self.assertTrue(result["feasible"])
        self.assertEqual(
            result["visits"],
            [{"id": "gallery", "name": "전시관", "arrival": 835, "departure": 860}],
        )

    def test_ten_minute_delay_reports_shortfall(self):
        result = self.replan(13, 50)

        self.assertFalse(result["feasible"])
        self.assertEqual(result["shortfall_minutes"], 10)
        self.assertEqual(result["visits"], [])

    def test_second_completion_checks_direct_trip_to_restaurant(self):
        first_replan = self.replan(13, 40)

        result = replan_after_visit(
            original_visits=first_replan["visits"],
            completed_id="gallery",
            actual_departure=14 * 60 + 21,
            places=self.places,
            end_id="restaurant",
            reservation_time=14 * 60 + 30,
            travel_times=self.travel_times,
        )

        self.assertEqual(result["visits"], [])
        self.assertFalse(result["feasible"])
        self.assertEqual(result["shortfall_minutes"], 1)

    def test_delay_offers_direct_route_from_bookstore(self):
        result = self.replan(13, 50)

        self.assertFalse(result["feasible"])
        self.assertEqual(result["shortfall_minutes"], 10)

        option = result["direct_option"]
        self.assertIsNotNone(option)
        self.assertEqual(option["destination_id"], "restaurant")
        self.assertEqual(option["skipped_ids"], ["gallery"])
        self.assertEqual(option["arrival"], 14 * 60 + 10)
        self.assertEqual(option["margin_minutes"], 20)
        self.assertTrue(option["on_time"])