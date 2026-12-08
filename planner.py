from itertools import permutations

def evaluate_visit(
    *,
    current_time: int,
    reservation_time: int,
    travel_to_place: int,
    travel_to_reservation: int,
    preferred_stay: int,
    minimum_stay: int,
) -> dict:
    """고정 예약 전에 중간 장소를 방문할 수 있는지 계산한다."""
    if not (0 <= current_time < 1440 and 0 <= reservation_time < 1440):
        raise ValueError("시각은 같은 날의 0~1439분으로 입력하세요.")
    if travel_to_place < 0 or travel_to_reservation < 0:
        raise ValueError("이동시간은 0분 이상이어야 해요.")
    if not 0 < minimum_stay <= preferred_stay:
        raise ValueError("최소 체류 시간은 0보다 크고 희망 체류 시간 이하여야 해요.")

    time_until_reservation = reservation_time - current_time
    total_travel = travel_to_place + travel_to_reservation
    available_stay = time_until_reservation - total_travel

    feasible = available_stay >= minimum_stay

    return {
        "feasible": feasible,
        "max_stay_minutes": max(0, available_stay), # 시간표상 가능한 최대치
        "planned_stay_minutes": min(preferred_stay, available_stay) if feasible else 0, # 실제로 일정에 넣을 시간
        "shortfall_minutes": max(0, minimum_stay - available_stay),
    }

# 스케줄 생성하기.
def build_schedule(start_time, stops):
    current_time = start_time
    schedule = []

    # 방문장소 list for
    for stop in stops:
        arrival = current_time + stop["travel_minutes"]
        departure = arrival + stop["stay_minutes"]

        schedule.append({
            "name": stop["name"],
            "arrival": arrival,
            "departure": departure,
        })

        current_time = departure

    return schedule

# 일정이 밀렸을 때 예약을 지킬 수 있는지 확인해보기
def check_reservation(schedule, travel_minutes, reservation_time):
    if not schedule: # 시간표가 비어있는지 확인하기
        raise ValueError("시간표에 방문 장소가 하나 이상 있어야 해요.")

    last_visit = schedule[-1] # 리스트의 마지막 항목 꺼내기
    arrival = last_visit["departure"] + travel_minutes
    margin = reservation_time - arrival

    return {
        "arrival": arrival,
        "margin": margin,
        "on_time": margin >= 0,
    }

# 남은 장소를 찾는 함수 추가
def remaining_stops_after(stops, completed_id):
    for index, stop in enumerate(stops):
        if stop["id"] == completed_id:
            return stops[index + 1:]

    raise ValueError(f"일정에 없는 장소 ID예요: {completed_id}")

def plan_remaining_visits(current_time, stops, reservation_time, final_travel):
    travel_total = final_travel
    minimum_total = 0

    for stop in stops:
        minimum = stop["minimum_stay"]
        if not 0 < minimum <= stop["stay_minutes"]:
            raise ValueError(f"{stop['name']}의 최소·희망 체류 시간을 확인해 주세요.")
        travel_total += stop["travel_minutes"]
        minimum_total += minimum

    available_stay = reservation_time - current_time - travel_total
    extra_minutes = available_stay - minimum_total

    if extra_minutes < 0:
        return {"feasible": False, "shortfall_minutes": -extra_minutes, "visits": []}

    planned_stops = []
    for stop in stops:
        preferred_extra = stop["stay_minutes"] - stop["minimum_stay"]
        added = min(preferred_extra, extra_minutes)
        extra_minutes -= added

        planned_stop = stop.copy()
        planned_stop["stay_minutes"] = stop["minimum_stay"] + added
        planned_stops.append(planned_stop)

    return {
        "feasible": True,
        "shortfall_minutes": 0,
        "visits": build_schedule(current_time, planned_stops),
    }

def choose_visit_order(start_id, place_ids, end_id, travel_times):
    best_order = None
    best_minutes = None

    for order in permutations(place_ids):
        route = [start_id, *order, end_id]
        total = 0

        for origin, destination in zip(route, route[1:]):
            minutes = travel_times.get((origin, destination))
            if minutes is None:
                break
            total += minutes
        else:
            if best_minutes is None or total < best_minutes:
                best_order = list(order)
                best_minutes = total

    if best_order is None:
        raise ValueError("이동시간이 확인된 경로로 모든 장소를 연결할 수 없어요.")

    return {"place_ids": best_order, "travel_minutes": best_minutes}


def create_initial_itinerary(
    start_id, start_time, places, end_id, reservation_time, travel_times
):
    places_by_id = {place["id"]: place for place in places}
    if len(places_by_id) != len(places):
        raise ValueError("방문 장소 ID가 중복됐어요.")

    route = choose_visit_order(start_id, list(places_by_id), end_id, travel_times)

    ordered_stops = []
    previous_id = start_id

    for place_id in route["place_ids"]:
        stop = places_by_id[place_id].copy()
        stop["travel_minutes"] = travel_times[(previous_id, place_id)]
        ordered_stops.append(stop)
        previous_id = place_id

    final_travel = travel_times[(previous_id, end_id)]
    plan = plan_remaining_visits(
        current_time=start_time,
        stops=ordered_stops,
        reservation_time=reservation_time,
        final_travel=final_travel,
    )

    for visit, stop in zip(plan["visits"], ordered_stops):
        visit["id"] = stop["id"]

    return {
        "place_ids": route["place_ids"],
        "travel_minutes": route["travel_minutes"],
        **plan,
    }

# 재계획 함수
def replan_after_visit(
    original_visits, completed_id, actual_departure,
    places, end_id, reservation_time, travel_times
):
    remaining_visits = remaining_stops_after(original_visits, completed_id)
    places_by_id = {place["id"]: place for place in places}

    remaining_stops = []
    previous_id = completed_id

    for visit in remaining_visits:
        place_id = visit["id"]
        stop = places_by_id[place_id].copy()
        stop["travel_minutes"] = travel_times[(previous_id, place_id)]
        remaining_stops.append(stop)
        previous_id = place_id

    final_travel = travel_times[(previous_id, end_id)]

    plan = plan_remaining_visits(
        current_time=actual_departure,
        stops=remaining_stops,
        reservation_time=reservation_time,
        final_travel=final_travel,
    )

    for visit, stop in zip(plan["visits"], remaining_stops):
        visit["id"] = stop["id"]

    plan["direct_option"] = None

    if not plan["feasible"] and remaining_stops:
        direct_minutes = travel_times.get((completed_id, end_id))

        if direct_minutes is not None:
            arrival = actual_departure + direct_minutes
            plan["direct_option"] = {
                "destination_id": end_id,
                "skipped_ids": [stop["id"] for stop in remaining_stops],
                "arrival": arrival,
                "margin_minutes": reservation_time - arrival,
                "on_time": arrival <= reservation_time,
            }

    return plan