import json
from pathlib import Path

from sentence_transformers import SentenceTransformer

from search import search_places
from semantic_search import find_candidates


cases = [
    ("비를 피하면서 작품을 감상하고 싶어", "gallery"),
    ("산책하고 싶어", "park"),
    ("배드민턴을 치고 싶어", None),
]

path = Path(__file__).with_name("places.json")
with path.open(encoding="utf-8-sig") as file:
    places = json.load(file)

model = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
passages = [f"passage: {p['name']}. {p['description']}" for p in places]
place_vectors = model.encode(passages, normalize_embeddings=True)

names = {place["id"]: place["name"] for place in places}

for query, expected_id in cases:
    keyword_results = search_places(query, places)
    candidates = find_candidates(query, places, model, place_vectors)

    expected_name = names.get(expected_id)
    keyword_first = keyword_results[0]["name"] if keyword_results else None
    semantic_first = candidates[0]["name"] if candidates else None

    print(f"\n질문: {query}")
    print(f"기대 결과: {expected_name or '근거 있는 장소 없음'}")
    print(f"키워드 1위: {keyword_first or '검색 결과 없음'}")
    print(f"의미 검색 1위: {semantic_first or '검색 결과 없음'}")