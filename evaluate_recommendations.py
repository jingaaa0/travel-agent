# 사용자에게 최종 전달되는 추천 결과를 평가

import json, sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


cases = [
    ("실내에서 사진 전시를 보고 싶어", "gallery"),
    ("사진 작품을 감상하고 싶어", "gallery"),
    ("조용히 앉아서 책을 읽고 싶어", "bookstore"),
    ("강변을 따라 걷고 싶어", "park"),
    ("비를 피하면서 배드민턴을 치고 싶어", None),
    ("실내에서 수영하고 싶어", None),
    ("자전거를 빌릴 수 있는 곳을 찾아줘", None),
]

holdout_cases = [
    ("물가를 따라 걸으면서 바람을 쐬고 싶어", "park"),
    ("비 오는 날 앉아서 독서할 장소가 필요해", "bookstore"),
    ("사진 전시를 보고 카메라도 대여하고 싶어", None),
]

camera_cases = [
    ("사진 전시를 보고 싶어", "gallery"),
    ("카메라를 대여하고 싶어", None),
    ("사진 전시를 보고 카메라도 대여하고 싶어", None),
    ("카메라를 꼭 대여해야 하고 사진 전시도 보고 싶어", None),
]

scores = {"장소 선택": [0, 0], "추천 보류": [0, 0]}
errors = 0

if "--camera" in sys.argv:
    selected_cases = camera_cases
    print("[복합 요청 진단]")
elif "--holdout" in sys.argv:
    selected_cases = holdout_cases
    print("[새 질문 평가]")
else:
    selected_cases = cases
    print("[기존 질문 평가]")

for query, expected_id in selected_cases:
    group = "추천 보류" if expected_id is None else "장소 선택"
    scores[group][1] += 1

    request = Request(
        "http://127.0.0.1:8000/places/recommend",
        data=json.dumps({"query": query}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=330) as response:
            result = json.load(response)
        actual_id = result["place_id"]
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
        errors += 1
        print(f"[오류] {query} | {error}", flush=True)
        continue

    matched = actual_id == expected_id
    if matched:
        scores[group][0] += 1

    label = "통과" if matched else "실패"
    print(
        f"[{label}] {query} | 기대: {expected_id} | 실제: {actual_id}",
        flush=True,
    )

print("\n[평가 결과]")
for group, (correct, total) in scores.items():
    print(f"{group}: {correct}/{total}")
print(f"요청·응답 오류: {errors}건")