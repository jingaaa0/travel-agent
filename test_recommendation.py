import unittest

from local_llm import Recommendation
from semantic_search import select_verified_place, matches_required_service
from semantic_search import (
    build_place_evidence,
    matches_required_service,
    select_verified_place,
)
from unittest.mock import patch
from main import get_recommendation

class RecommendationTests(unittest.TestCase):
    def setUp(self):
        self.gallery = {
            "id": "gallery",
            "name": "작은전시관",
            "description": "실내에서 사진 전시를 관람할 수 있는 전시관",
        }
        self.candidates = [self.gallery]

    def test_accepts_evidence_with_correct_place_label(self):
        answer = Recommendation(
            place_id="gallery",
            evidence="[gallery] 작은전시관: 실내에서 사진 전시를 관람할 수 있는 전시관",
        )

        selected = select_verified_place(answer, self.candidates)

        self.assertEqual(selected["id"], "gallery")

    def test_rejects_facility_missing_from_source(self):
        answer = Recommendation(
            place_id="gallery",
            evidence="실내에서 사진 전시를 관람할 수 있는 전시관. 배드민턴 시설도 있어요.",
        )

        with self.assertRaises(ValueError):
            select_verified_place(answer, self.candidates)

    def test_abstention_returns_no_place(self):
        answer = Recommendation(place_id=None, evidence="")

        selected = select_verified_place(answer, self.candidates)

        self.assertIsNone(selected)

    def test_string_null_with_empty_evidence_means_abstention(self):
        answer = Recommendation(place_id="null", evidence="")

        selected = select_verified_place(answer, self.candidates)

        self.assertIsNone(selected)

class RequiredServiceTests(unittest.TestCase):
    def test_camera_rental_depends_on_verified_service(self):
        query = "사진 전시를 보고 카메라도 대여하고 싶어"

        gallery_without_rental = {"verified_services": []}
        gallery_with_rental = {"verified_services": ["camera_rental"]}

        self.assertFalse(matches_required_service(query, gallery_without_rental))
        self.assertTrue(matches_required_service(query, gallery_with_rental))

    def test_evidence_mentions_rental_only_when_verified(self):
        place = {
            "description": "실내 사진 전시장",
            "verified_services": [],
        }
        self.assertEqual(build_place_evidence(place), "실내 사진 전시장")

        place["verified_services"] = ["camera_rental"]
        self.assertEqual(
            build_place_evidence(place),
            "실내 사진 전시장. 확인된 서비스: 카메라 대여.",
        )

class RecommendationFlowTests(unittest.TestCase):
    def test_no_candidates_skips_model_and_returns_no_recommendation(self):
        with (
            patch("main.load_search_data", return_value=([], None, None)),
            patch("main.find_candidates", return_value=[]),
            patch("main.generate_answer") as generate_answer,
        ):
            result = get_recommendation("사진 전시를 보고 카메라도 대여하고 싶어")

        self.assertEqual(result, {"place_id": None, "evidence": ""})
        generate_answer.assert_not_called()