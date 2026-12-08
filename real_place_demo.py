import json
from datetime import date
from pathlib import Path

from search import search_places


def to_minutes(value):
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def check_regular_hours(place, visit_date, arrival, stay_minutes):
    hours = place["regular_hours"]

    if visit_date.month not in hours["months"]:
        return False, "이 달의 관람시간 자료가 없어요."

    if visit_date.weekday() == hours["closed_weekday"]:
        return False, "정기 휴궁 요일이에요."

    if arrival < to_minutes(hours["opens"]):
        return False, "개장 전이에요."

    if arrival > to_minutes(hours["last_entry"]):
        return False, "입장 마감이 지났어요."

    if arrival + stay_minutes > to_minutes(hours["closes"]):
        return False, "관람을 마치기 전에 문을 닫아요."

    return True, "입장 시각과 체류 시간이 정규 관람시간에 들어와요."

def replan_palace_visit(place, visit_date, planned_arrival, delay_minutes, stay_minutes):
    if delay_minutes < 0 or stay_minutes <= 0:
        raise ValueError("지연은 0분 이상, 관람 시간은 1분 이상이어야 해요.")

    arrival = planned_arrival + delay_minutes
    hours = place["regular_hours"]

    # 먼저 실제 도착 시각에 최소 1분이라도 관람할 수 있는지 확인해요.
    can_enter, reason = check_regular_hours(place, visit_date, arrival, 1)
    if not can_enter:
        return {
            "status": "unavailable",
            "arrival": arrival,
            "reason": reason,
        }

    available_minutes = to_minutes(hours["closes"]) - arrival
    if stay_minutes > available_minutes:
        return {
            "status": "shorten_visit",
            "arrival": arrival,
            "max_stay_minutes": available_minutes,
            "shortfall_minutes": stay_minutes - available_minutes,
        }

    return {
        "status": "as_planned",
        "arrival": arrival,
        "departure": arrival + stay_minutes,
    }

def find_palace_alternatives(
    places, original_id, visit_date, arrival_by_id, stay_minutes
):
    alternatives = []

    for place in places:
        place_id = place["id"]
        if place_id == original_id:
            continue

        arrival = arrival_by_id.get(place_id)
        if arrival is None:
            continue

        fits, _ = check_regular_hours(place, visit_date, arrival, stay_minutes)
        if fits:
            alternatives.append({
                "place_id": place_id,
                "name": place["name"],
                "arrival": arrival,
                "departure": arrival + stay_minutes,
                "source_url": place["source_url"],
            })

    return alternatives

if __name__ == "__main__":
    path = Path(__file__).with_name("seoul_palaces.json")
    with path.open(encoding="utf-8-sig") as file:
        places = json.load(file)

    while True:
        raw_date = input("방문 날짜를 입력하세요 (예: 2026-11-29): ").strip()
        try:
            visit_date = date.fromisoformat(raw_date)
            break
        except ValueError:
            print("2026-11-29처럼 실제 달력에 있는 날짜를 입력해 주세요.")
    arrival = to_minutes(input("도착 예정 시각 (예: 18:00): ").strip())
    stay = int(input("희망 관람 시간(분): "))
    if stay <= 0:
        raise ValueError("관람 시간은 1분 이상으로 입력해 주세요.")

    available = []
    for place in places:
        fits, reason = check_regular_hours(place, visit_date, arrival, stay)
        print(f"{place['name']} · {reason}")
        if fits:
            available.append(place)

    matches = search_places("궁궐", available)
    print("\n[정규 운영 기준 검색 결과 · 공휴일 예외와 임시 변경 미반영]")
    if not matches:
        print("조건을 충족하는 궁궐이 없어요.")

    for match in matches:
        print(match["name"])