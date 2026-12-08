from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from planner import evaluate_visit, plan_remaining_visits, create_initial_itinerary, replan_after_visit
from urllib.error import HTTPError, URLError
from local_llm import generate_answer
from semantic_search import (
    build_recommendation_prompt,
    find_candidates,
    load_search_data,
    select_verified_place,
)
from pathlib import Path
from fastapi.responses import FileResponse
import json
from datetime import date, time
from real_place_demo import check_regular_hours
from palace_delay_demo import interpret_delay
from real_place_demo import replan_palace_visit, find_palace_alternatives

app = FastAPI(title="여행 일정 플래너")


class VisitRequest(BaseModel):
    current_time: int = Field(ge=0, lt=1440, description="출발 시각 (자정부터 지난 분)")
    reservation_time: int = Field(ge=0, lt=1440, description="예약 시각 (자정부터 지난 분)")
    travel_to_place: int = Field(ge=0, description="중간 장소까지 이동시간 (분)")
    travel_to_reservation: int = Field(ge=0, description="중간 장소에서 예약 장소까지 이동시간 (분)")
    preferred_stay: int = Field(gt=0, description="희망 체류 시간 (분)")
    minimum_stay: int = Field(gt=0, description="최소 체류 시간 (분)")


@app.post("/visits/evaluate")
def evaluate_visit_api(request: VisitRequest):
    try:
        return evaluate_visit(**request.model_dump()) # 요청 데이터를 딕셔너리로 바꾸고 ** 는 그 안의 값을 evaluate_visit() 처럼 이름에 맞춰 전달.
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

class RemainingStop(BaseModel):
    name: str = Field(min_length=1)
    travel_minutes: int = Field(ge=0)
    stay_minutes: int = Field(gt=0)
    minimum_stay: int = Field(gt=0)


class ReplanRequest(BaseModel):
    current_time: int = Field(ge=0, lt=1440)
    reservation_time: int = Field(ge=0, lt=1440)
    final_travel: int = Field(ge=0)
    stops: list[RemainingStop]


@app.post("/itineraries/replan")
def replan_itinerary(request: ReplanRequest):
    try:
        return plan_remaining_visits(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

class PlaceSearchRequest(BaseModel):
    query: str = Field(min_length=1)


def get_recommendation(query: str):
    query = query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="여행 요청을 입력해 주세요.")

    places, model, place_vectors = load_search_data()
    candidates = find_candidates(query, places, model, place_vectors)
    if not candidates:
        return {"place_id": None, "evidence": ""}
    prompt = build_recommendation_prompt(query, candidates)

    try:
        answer = generate_answer(prompt)
        selected = select_verified_place(answer, candidates)
    except (HTTPError, URLError, TimeoutError) as error:
        raise HTTPException(status_code=503, detail="로컬 모델 호출에 실패했어요.") from error
    except ValueError as error:
        raise HTTPException(status_code=502, detail="모델 응답 검증에 실패했어요.") from error

    if selected is None:
        return {"place_id": None, "evidence": ""}

    return {
        "place_id": selected["id"],
        "evidence": selected["description"],
    }

class VisitPreviewRequest(BaseModel):
    query: str = Field(min_length=1)
    available_minutes: int = Field(ge=0, lt=1440)
    travel_to_place: int = Field(ge=0)
    travel_to_reservation: int = Field(ge=0)
    preferred_stay: int = Field(gt=0)
    minimum_stay: int = Field(gt=0)

@app.post("/places/recommend")
def recommend_place(request: PlaceSearchRequest):
    return get_recommendation(request.query)


@app.post("/itineraries/preview-visit")
def preview_recommended_visit(request: VisitPreviewRequest):
    if request.minimum_stay > request.preferred_stay:
        raise HTTPException(
            status_code=422,
            detail="최소 체류 시간은 희망 체류 시간 이하여야 해요.",
        )

    recommendation = get_recommendation(request.query)

    if recommendation["place_id"] is None:
        return {
            "status": "no_recommendation",
            "recommendation": recommendation,
            "visit": None,
        }

    visit = evaluate_visit(
        current_time=0,
        reservation_time=request.available_minutes,
        travel_to_place=request.travel_to_place,
        travel_to_reservation=request.travel_to_reservation,
        preferred_stay=request.preferred_stay,
        minimum_stay=request.minimum_stay,
    )

    return {
        "status": "feasible" if visit["feasible"] else "insufficient_time",
        "recommendation": recommendation,
        "visit": visit,
    }

class PlanPlace(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    stay_minutes: int = Field(gt=0)
    minimum_stay: int = Field(gt=0)


class TravelLeg(BaseModel):
    origin: str = Field(min_length=1)
    destination: str = Field(min_length=1)
    minutes: int = Field(ge=0)


class InitialPlanRequest(BaseModel):
    start_id: str = Field(min_length=1)
    start_time: int = Field(ge=0, lt=1440)
    end_id: str = Field(min_length=1)
    reservation_time: int = Field(ge=0, lt=1440)
    places: list[PlanPlace] = Field(min_length=1, max_length=5)
    travel_legs: list[TravelLeg]


@app.post("/itineraries/plan")
def plan_itinerary(request: InitialPlanRequest):
    travel_times = {}

    for leg in request.travel_legs:
        key = (leg.origin, leg.destination)
        if key in travel_times:
            raise HTTPException(status_code=422, detail="같은 방향의 이동 구간이 중복됐어요.")
        travel_times[key] = leg.minutes

    try:
        return create_initial_itinerary(
            start_id=request.start_id,
            start_time=request.start_time,
            places=[place.model_dump() for place in request.places],
            end_id=request.end_id,
            reservation_time=request.reservation_time,
            travel_times=travel_times,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

class ScheduledVisit(BaseModel):
    id: str
    name: str
    arrival: int = Field(ge=0, lt=1440)
    departure: int = Field(ge=0, lt=1440)


class CompleteVisitRequest(BaseModel):
    trip: InitialPlanRequest
    visits: list[ScheduledVisit] = Field(min_length=1, max_length=5)
    completed_id: str
    actual_departure: int = Field(ge=0, lt=1440)


@app.post("/itineraries/complete-visit")
def complete_visit(request: CompleteVisitRequest):
    trip = request.trip
    place_ids = [place.id for place in trip.places]
    visit_ids = [visit.id for visit in request.visits]

    if len(set(place_ids)) != len(place_ids):
        raise HTTPException(status_code=422, detail="여행 장소 ID가 중복됐어요.")
    if len(set(visit_ids)) != len(visit_ids):
        raise HTTPException(status_code=422, detail="시간표에 같은 방문 ID가 두 번 있어요.")
    if not set(visit_ids).issubset(place_ids):
        raise HTTPException(status_code=422, detail="시간표에 여행 목록에 없는 장소가 있어요.")
    if request.completed_id != visit_ids[0]:
        raise HTTPException(status_code=422, detail="현재 시간표의 첫 장소부터 완료해 주세요.")

    travel_times = {}
    for leg in trip.travel_legs:
        key = (leg.origin, leg.destination)
        if key in travel_times:
            raise HTTPException(status_code=422, detail="같은 방향의 이동 구간이 중복됐어요.")
        travel_times[key] = leg.minutes

    try:
        return replan_after_visit(
            original_visits=[visit.model_dump() for visit in request.visits],
            completed_id=request.completed_id,
            actual_departure=request.actual_departure,
            places=[place.model_dump() for place in trip.places],
            end_id=trip.end_id,
            reservation_time=trip.reservation_time,
            travel_times=travel_times,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except KeyError as error:
        raise HTTPException(
            status_code=422,
            detail=f"재계획에 필요한 이동 구간이 없어요: {error.args[0]}",
        ) from error

PROJECT_DIR = Path(__file__).resolve().parent


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PROJECT_DIR / "index.html")


@app.get("/demo/trip", include_in_schema=False)
def sample_trip():
    return FileResponse(PROJECT_DIR / "sample_plan.json", media_type="application/json")

class PalaceRequest(BaseModel):
    query: str = Field(min_length=1)
    visit_date: date
    arrival: time
    stay_minutes: int = Field(gt=0, le=1440)


@app.post("/palaces/recommend")
def recommend_palace(request: PalaceRequest):
    query = request.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="원하는 활동을 입력해 주세요.")

    path = PROJECT_DIR / "seoul_palaces.json"
    with path.open(encoding="utf-8-sig") as file:
        palaces = json.load(file)

    arrival_minutes = request.arrival.hour * 60 + request.arrival.minute
    eligible = []
    excluded = []

    for palace in palaces:
        fits, reason = check_regular_hours(
            palace, request.visit_date, arrival_minutes, request.stay_minutes
        )
        if fits:
            eligible.append(palace)
        else:
            excluded.append({"name": palace["name"], "reason": reason})

    response = {
        "recommendation": None,
        "excluded": excluded,
        "basis": "정규 운영 기준 · 공휴일 예외와 임시 변경 미반영",
    }

    if not eligible:
        response["status"] = "no_available_place"
        return response

    # 기존 검색 모델을 재사용하고, 이번 후보인 궁궐의 설명을 벡터로 바꿔요.
    _, model, _ = load_search_data()
    passages = [
        f"passage: {place['name']}. {place['description']}"
        for place in eligible
    ]
    vectors = model.encode(passages, normalize_embeddings=True)
    candidates = find_candidates(query, eligible, model, vectors)

    if candidates:
        prompt = build_recommendation_prompt(query, candidates)
        try:
            answer = generate_answer(prompt)
            selected = select_verified_place(answer, candidates)
        except (HTTPError, URLError, TimeoutError) as error:
            raise HTTPException(status_code=503, detail="로컬 모델 호출에 실패했어요.") from error
        except ValueError as error:
            raise HTTPException(status_code=502, detail="추천 근거 검증에 실패했어요.") from error

        if selected is not None:
            source = next(place for place in eligible if place["id"] == selected["id"])
            response["status"] = "recommended"
            response["recommendation"] = {
                "place_id": selected["id"],
                "name": selected["name"],
                "evidence": selected["description"],
                "source_url": source["source_url"],
                "checked_on": source["checked_on"],
            }
            return response

    response["status"] = "insufficient_evidence"
    return response

class PalaceDelayRequest(BaseModel):
    place_id: str
    visit_date: date
    arrival: time
    stay_minutes: int = Field(gt=0, le=1440)
    message: str = Field(min_length=1)


@app.post("/palaces/replan")
def replan_palace(request: PalaceDelayRequest):
    path = PROJECT_DIR / "seoul_palaces.json"
    with path.open(encoding="utf-8-sig") as file:
        places = json.load(file)

    place = next((p for p in places if p["id"] == request.place_id), None)
    if place is None:
        raise HTTPException(status_code=404, detail="등록되지 않은 궁궐이에요.")

    try:
        report = interpret_delay(request.message)
    except (HTTPError, URLError, TimeoutError) as error:
        raise HTTPException(status_code=503, detail="로컬 모델 호출에 실패했어요.") from error
    except ValueError as error:
        raise HTTPException(status_code=502, detail="지연 시간 해석에 실패했어요.") from error

    if report.delay_minutes is None:
        return {"status": "needs_clarification"}

    planned_arrival = request.arrival.hour * 60 + request.arrival.minute
    if planned_arrival + report.delay_minutes >= 1440:
        raise HTTPException(status_code=422, detail="당일 안에 도착하는 일정만 지원해요.")

    result = replan_palace_visit(
        place=place,
        visit_date=request.visit_date,
        planned_arrival=planned_arrival,
        delay_minutes=report.delay_minutes,
        stay_minutes=request.stay_minutes,
    )

    if result["status"] == "unavailable":
        result["alternative_candidates"] = [
            {"place_id": other["id"], "name": other["name"]}
            for other in places
            if other["id"] != place["id"]
        ]

    return {"delay_minutes": report.delay_minutes, **result}

class PalaceAlternativeRequest(BaseModel):
    original_id: str
    alternative_id: str
    visit_date: date
    arrival: time
    stay_minutes: int = Field(gt=0, le=1440)


@app.post("/palaces/alternatives")
def check_palace_alternative(request: PalaceAlternativeRequest):
    with (PROJECT_DIR / "seoul_palaces.json").open(encoding="utf-8-sig") as file:
        places = json.load(file)

    known_ids = {place["id"] for place in places}
    if request.original_id not in known_ids or request.alternative_id not in known_ids:
        raise HTTPException(status_code=422, detail="등록되지 않은 궁궐 ID예요.")
    if request.original_id == request.alternative_id:
        raise HTTPException(status_code=422, detail="다른 궁궐을 선택해 주세요.")

    arrival = request.arrival.hour * 60 + request.arrival.minute
    alternatives = find_palace_alternatives(
        places=places,
        original_id=request.original_id,
        visit_date=request.visit_date,
        arrival_by_id={request.alternative_id: arrival},
        stay_minutes=request.stay_minutes,
    )
    return {"alternatives": alternatives}