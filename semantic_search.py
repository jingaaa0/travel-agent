import json
from local_llm import generate_answer
from pathlib import Path
from sentence_transformers import SentenceTransformer
from search import search_places
from planner import evaluate_visit
from functools import lru_cache

def matches_required_service(query, place):
    needs_camera_rental = "카메라" in query and "대여" in query

    if needs_camera_rental:
        return "camera_rental" in place.get("verified_services", [])

    return True

def build_place_evidence(place):
    description = place["description"]
    services = place.get("verified_services", [])

    if "camera_rental" in services:
        return f"{description}. 확인된 서비스: 카메라 대여."

    return description

def find_candidates(query, places, model, place_vectors):
    query_vector = model.encode(f"query: {query}", normalize_embeddings=True)
    scores = place_vectors @ query_vector
    ranking = sorted(range(len(places)), key=lambda i: scores[i], reverse=True)

    candidates = []
    for index in ranking:
        place = places[index]

        if not matches_required_service(query, place):
            continue

        candidates.append({
            "id": place["id"],
            "name": place["name"],
            "description": build_place_evidence(place),
            "score": float(scores[index]),
        })

    return candidates

def build_recommendation_prompt(query, candidates):
    sources = []
    for place in candidates:
        sources.append(
            f"ID: {place['id']}\n"
            f"이름: {place['name']}\n"
            f"설명: {place['description']}"
        )

    source_text = "\n".join(sources)

    return f"""여행자의 요청을 읽고 아래 장소 자료만 근거로 답하세요.

여행자 요청: {query}

장소 자료:
{source_text}

답변 규칙:
- JSON 객체 하나를 반환하세요. 필드는 place_id와 evidence입니다.
- 장소 설명이 요청의 모든 필수 조건을 뒷받침하면 해당 장소의 ID를 place_id에 쓰세요.
- evidence에는 선택한 장소의 '설명: ' 뒤에 있는 문장만 그대로 복사하세요. ID, 이름, '설명: ' 표시는 제외하세요.
- 자료가 부족하면 place_id는 null, evidence는 빈 문자열로 반환하세요.
- 먼저 여행자가 하려는 행동을 확인하세요. 설명이 그 행동을 직접 뒷받침할 때만 장소를 선택하세요. 같은 행동을 다르게 표현한 경우는 허용하세요.
- 대여, 수업, 예약처럼 특정 서비스가 필요한 요청은 해당 서비스 제공 근거가 설명에 있어야 합니다. 근거가 없으면 place_id는 null, evidence는 빈 문자열로 반환하세요.
- 자료에 없는 시설이나 활동은 추측하지 마세요."""

# 검증 함수
def select_verified_place(answer, candidates):
    if answer.place_id is None or answer.place_id == "null":
        if answer.evidence != "":
            raise ValueError("추천을 보류한 응답에 근거 문장이 들어 있어요.")
        return None

    for place in candidates:
        if place["id"] == answer.place_id:
            description = place["description"]
            evidence = answer.evidence.strip()

            allowed_evidence = {
                description,
                f"설명: {description}",
                f"[{place['id']}] {place['name']}: {description}",
            }

            if evidence not in allowed_evidence:
                raise ValueError("추천 근거가 해당 장소의 원문 설명과 다릅니다.")

            return place

    raise ValueError("검색 후보에 없는 장소 ID입니다.")

def preview_visit(selected):
    print(f"\n[{selected['name']} 방문 가능 여부]")

    available = int(input("다음 예약까지 몇 분 남았나요? "))
    travel_to_place = int(input(f"여기서 {selected['name']}까지 이동시간(분): "))
    travel_to_booking = int(input("그 장소에서 예약 장소까지 이동시간(분): "))
    preferred = int(input("희망 체류 시간(분): "))
    minimum = int(input("최소 체류 시간(분): "))

    if not 0 <= available < 1440:
        raise ValueError("예약까지 남은 시간은 0~1439분으로 입력해 주세요.")

    result = evaluate_visit(
        current_time=0,
        reservation_time=available,
        travel_to_place=travel_to_place,
        travel_to_reservation=travel_to_booking,
        preferred_stay=preferred,
        minimum_stay=minimum,
    )

    if result["feasible"]:
        stay = result["planned_stay_minutes"]
        print(f"방문 가능 · {selected['name']}에 {stay}분 머물 수 있어요.")
    else:
        missing = result["shortfall_minutes"]
        print(f"방문 불가 · 최소 {minimum}분 머물려면 {missing}분이 더 필요해요.")

# 첫 호출에서 준비한 결과를 기억함
@lru_cache(maxsize=1)
def load_search_data():
    path = Path(__file__).with_name("places.json")
    with path.open(encoding="utf-8-sig") as file:
        places = json.load(file)

    model = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
    passages = [
        f"passage: {place['name']}. {place['description']}"
        for place in places
    ]
    place_vectors = model.encode(passages, normalize_embeddings=True)
    return places, model, place_vectors

if __name__ == "__main__":
    places, model, place_vectors = load_search_data()
    while True:
        query = input("\n어떤 장소를 찾나요? (끝내려면 '종료'): ").strip()
        if query == "종료":
            break
        if not query:
            continue

        print("\n[키워드 검색]")
        matches = search_places(query, places)
        if matches:
            for match in matches:
                print(match["name"], match["matched"])
        else:
            print("일치하는 장소 없음")

        print("\n[의미 검색]")
        candidates = find_candidates(query, places, model, place_vectors)
        if not candidates:
            print("현재 자료로는 요청한 서비스를 확인할 수 없어요.")
            continue

        for candidate in candidates:
            print(f"{candidate['name']} | 유사도 {candidate['score']:.3f}")
            print(f"  장소 설명: {candidate['description']}")

        prompt = build_recommendation_prompt(query, candidates)
        print("\n[AI 추천]")

        try:
            answer = generate_answer(prompt)
            print("모델 응답:", answer.model_dump_json())

            selected = select_verified_place(answer, candidates)
            if selected is None:
                print("일정 후보 없음 · 현재 자료로는 확인할 수 없어요.")
            else:
                print(f"일정 후보: [{selected['id']}] {selected['name']}")
                try:
                    preview_visit(selected)
                except ValueError as error:
                    print(f"시간 입력을 확인해 주세요: {error}")
        except ValueError as error:
            print(f"응답 검증 실패: {error}")