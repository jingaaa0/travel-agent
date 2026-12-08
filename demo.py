import json
from pathlib import Path
from planner import build_schedule, evaluate_visit, remaining_stops_after, plan_remaining_visits


# 숫자로 받기
def parse_time(text):
    parts = text.strip().split(":")

    if len(parts) != 2:
        raise ValueError("시각은 14:40처럼 입력해 주세요.")

    hour, minute = map(int, parts)

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("시는 0~23, 분은 0~59 범위로 입력해 주세요.")

    return hour * 60 + minute

trip_path = Path(__file__).with_name("trip.json")
with trip_path.open(encoding="utf-8-sig") as file:
    trip = json.load(file)

stops = trip["stops"]
reservation = trip["reservation"]
reservation_time = parse_time(reservation["time"])

schedule = build_schedule(parse_time(trip["start_time"]), stops)

print("[원래 일정]")
for visit in schedule:
    arrival = visit["arrival"]
    departure = visit["departure"]
    print(
        f"{visit['name']} | "
        f"{arrival // 60:02d}:{arrival % 60:02d} ~ "
        f"{departure // 60:02d}:{departure % 60:02d}"
    )
print(f"{reservation['name']} 예약 | {reservation['time']}")

print("\n[방문한 장소 선택]")
for stop in stops:
    print(f"{stop['id']} → {stop['name']}")

while True:
    completed_id = input("방금 방문을 마친 장소 ID: ").strip()
    try:
        remaining = remaining_stops_after(stops, completed_id)
        break
    except ValueError as error:
        print(error)

while True:
    try:
        actual_departure = parse_time(input("실제 출발 시각 (예: 14:40): "))
        break
    except ValueError:
        print("00:00부터 23:59 사이의 시각을 입력해 주세요.")

if not remaining:
    arrival = actual_departure + reservation["travel_minutes"]
    margin = reservation_time - arrival
    if margin >= 0:
        print(f"{reservation['name']}까지 바로 이동하면 예약까지 {margin}분 여유가 있어요.")
    else:
        print(f"{reservation['name']}까지 바로 이동해도 예약에 {-margin}분 늦어요.")

elif len(remaining) == 1:
    next_stop = remaining[0]
    result = evaluate_visit(
        current_time=actual_departure,
        reservation_time=reservation_time,
        travel_to_place=next_stop["travel_minutes"],
        travel_to_reservation=reservation["travel_minutes"],
        preferred_stay=next_stop["stay_minutes"],
        minimum_stay=next_stop["minimum_stay"],
    )

    if result["feasible"]:
        print(f"{next_stop['name']}에 {result['planned_stay_minutes']}분 머물 수 있어요.")
    else:
        print(
            f"{next_stop['name']}에 최소 {next_stop['minimum_stay']}분 머물려면 "
            f"{result['shortfall_minutes']}분 부족해요."
        )
else:
    result = plan_remaining_visits(
        current_time=actual_departure,
        stops=remaining,
        reservation_time=reservation_time,
        final_travel=reservation["travel_minutes"],
    )

    if result["feasible"]:
        for visit in result["visits"]:
            arrival = visit["arrival"]
            departure = visit["departure"]
            print(
                f"{visit['name']} | "
                f"{arrival // 60:02d}:{arrival % 60:02d} ~ "
                f"{departure // 60:02d}:{departure % 60:02d} "
                f"({departure - arrival}분 체류)"
            )
    else:
        print(f"모든 장소에 최소 시간만큼 머물려면 {result['shortfall_minutes']}분 부족해요.")
