import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from local_llm import generate_answer
from real_place_demo import replan_palace_visit, to_minutes


class DelayReport(BaseModel):
    delay_minutes: int | None = Field(ge=0)


def interpret_delay(message):
    prompt = f"""여행자가 원래 도착 예정 시각보다 얼마나 늦는지 읽으세요.
delay_minutes에는 여행자가 명시한 지연 시간을 분 단위 정수로 넣으세요.
예: 반 시간 늦는다 → 30. 제시간에 도착한다 → 0.
지연 시간이 불분명하거나 서로 다른 시간이 제시되면 null을 넣으세요.
'19시 50분 도착' 같은 시각 자체를 지연 시간으로 변환하지 마세요.
숫자를 추측하지 마세요.

여행자 메시지: {message}"""

    return generate_answer(prompt, DelayReport)


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


if __name__ == "__main__":
    path = Path(__file__).with_name("seoul_palaces.json")
    with path.open(encoding="utf-8-sig") as file:
        palaces = json.load(file)

    palace = next(place for place in palaces if place["id"] == "changgyeonggung")
    print("기준 일정: 11월 29일 창경궁 · 19:30 도착 · 80분 관람")

    while True:
        message = input("\n도착 상황을 알려주세요 (끝내려면 '종료'): ").strip()
        if message == "종료":
            break
        if not message:
            continue

        try:
            report = interpret_delay(message)
        except ValueError:
            print("시간 정보를 읽지 못했어요. 몇 분 늦는지 다시 알려주세요.")
            continue

        if report.delay_minutes is None:
            print("예정 시각보다 몇 분 늦어질까요?")
            continue

        result = replan_palace_visit(
            place=palace,
            visit_date=date(2026, 11, 29),
            planned_arrival=to_minutes("19:30"),
            delay_minutes=report.delay_minutes,
            stay_minutes=80,
        )

        print(f"해석한 지연: {report.delay_minutes}분")
        print(f"변경된 도착: {clock(result['arrival'])}")

        if result["status"] == "as_planned":
            print(f"예정대로 80분 관람할 수 있어요. 종료는 {clock(result['departure'])}예요.")
        elif result["status"] == "shorten_visit":
            print(f"희망한 80분보다 {result['shortfall_minutes']}분 부족해요.")
            print(f"관람 시간을 최대 {result['max_stay_minutes']}분으로 줄일 수 있어요.")
        else:
            print(f"방문하기 어려워요. {result['reason']}")