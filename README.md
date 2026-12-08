# Travel Agent · 하루 여행 플래너

> 🚧 **개발 진행 중 (Work in Progress)**
>
> 아직 완성되지 않은 프로젝트입니다. 핵심 기능을 구현하고 검증하며, 기능 확장과 개선을 진행하고 있습니다.

자연어로 원하는 활동을 찾고, 예약 시간과 장소 운영시간을 기준으로 여행 일정을 계산하는 Python 프로젝트입니다. 도착이 늦어지면 관람 시간 단축 또는 다른 궁궐 방문 가능 여부를 확인합니다.

LLM은 장소 선택과 지연 시간 해석을 담당하고, 시간 계산과 방문 가능 여부는 Python 규칙으로 검증합니다.

## 구현한 기능

- **근거 기반 장소 추천:** 다국어 임베딩으로 후보를 검색하고, 로컬 LLM이 선택한 장소 ID와 근거 문장을 원본 자료와 대조합니다.
- **일정 생성 및 재계획:** 이동시간, 희망·최소 체류시간, 마지막 예약 시간을 기준으로 방문 순서를 계산합니다. 방문 완료 시 실제 출발 시각을 반영합니다.
- **궁궐 운영시간 확인:** 정기 휴궁일, 입장 마감, 관람 종료 시각을 확인하고 추천 후보에서 제외합니다.
- **자연어 지연 처리:** “60분 늦을 것 같아”를 구조화된 데이터로 해석합니다. 시간이 불명확하면 추가 질문 상태를 반환합니다.
- **대안 검증:** 원래 방문이 불가능하면 다른 궁궐 후보를 제공하고, 사용자가 입력한 대안 도착 시각으로 다시 확인합니다.
- **웹 화면 및 API 문서:** FastAPI에서 HTML 화면과 Swagger UI를 제공합니다.

## 처리 흐름

```mermaid
flowchart LR
    A[사용자 입력] --> B[FastAPI / Pydantic 검증]
    B --> C[임베딩 검색 / 로컬 LLM 해석]
    C --> D[추천 근거 검증 / 시간 계산]
    D --> E{방문 가능 여부}
    E --> F[예정대로 방문]
    E --> G[관람 시간 단축]
    E --> H[다른 궁궐 후보 확인]
```

현재 흐름은 Python 함수와 조건문으로 구현되어 있습니다. LangGraph 연결은 후속 작업이며 이 버전에는 포함되어 있지 않습니다.

## 기술 스택

| 영역 | 사용 기술 |
| --- | --- |
| API / 데이터 검증 | FastAPI, Pydantic |
| 로컬 LLM | Ollama, `qwen2.5:3b` |
| 의미 검색 | Sentence Transformers, `intfloat/multilingual-e5-small` |
| 화면 | HTML, CSS, JavaScript |
| 테스트 | unittest, FastAPI TestClient, unittest.mock |

## 실행 방법

Python 3.13에서 확인한 프로젝트입니다. 아래 명령은 저장소 루트에서 실행합니다.

```powershell
git clone https://github.com/jingaaa0/travel-agent.git
cd travel-agent
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

AI 기능을 사용하려면 [Ollama](https://ollama.com/)를 설치하고 모델을 준비합니다.

```powershell
ollama pull qwen2.5:3b
ollama serve
```

Ollama 앱이 이미 실행 중이면 `ollama serve`를 별도로 실행할 필요가 없습니다. 모델 서버 주소는 현재 `http://localhost:11434`로 설정되어 있습니다.

다른 터미널에서 웹 서버를 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

- 웹 화면: http://127.0.0.1:8000
- API 문서: http://127.0.0.1:8000/docs
- macOS/Linux에서는 `.\.venv\Scripts\python.exe` 대신 `.venv/bin/python`을 사용합니다.
- 의미 검색 첫 실행 시 Hugging Face에서 임베딩 모델을 내려받으므로 인터넷 연결과 초기 로딩 시간이 필요합니다.

## 데모 시나리오

궁궐 데이터는 **11월 일반관람** 예시입니다. 재현할 때는 아래 날짜를 사용하세요.

1. 궁궐 추천에서 `서울 궁궐 관람`, `2026-11-29`, `15:30`, `60분`을 입력합니다.
2. 경복궁을 대상으로 `60분 늦을 것 같아`를 입력하면 변경 도착 시각이 `16:30`이 되어 입장 불가로 처리됩니다.
3. 대안 후보 창경궁의 도착 시각을 `17:00`으로 입력하면 `18:00`까지 관람 가능한지 확인합니다.
4. 동일한 대안 요청을 `2026-11-30`으로 바꾸면 정기 휴궁일 규칙에 따라 제외됩니다.

추천 결과는 로컬 모델의 응답에 따라 달라질 수 있습니다. 특정 궁궐을 지정한 시나리오는 `/docs`의 `/palaces/replan`과 `/palaces/alternatives`에서도 재현할 수 있습니다.

## 테스트

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

테스트는 시간 경계, 방문 순서, 지연 후 재계획, 추천 근거 검증, 궁궐 대안 및 API 연결을 검사합니다. API 통합 테스트는 LLM의 지연 해석 결과를 고정하므로 Ollama 서버 없이 실행할 수 있습니다. 실제 모델의 자연어 해석 품질은 별도로 확인해야 합니다.

2026-12-08 기준 Windows / Python 3.13 환경에서 **26개 테스트가 모두 통과**했습니다.

## 주요 파일

| 파일 | 역할 |
| --- | --- |
| `main.py`, `index.html` | API와 웹 화면 |
| `planner.py` | 방문 순서, 체류시간, 재계획 계산 |
| `semantic_search.py`, `local_llm.py` | 의미 검색, LLM 호출, 추천 근거 검증 |
| `real_place_demo.py`, `palace_delay_demo.py` | 궁궐 운영시간 및 자연어 지연 처리 |
| `places.json`, `seoul_palaces.json` | 샘플 장소와 궁궐 운영정보 |
| `sample_plan.json`, `trip.json` | 데모 일정 입력 |
| `test_*.py` | 자동화 테스트 |

## 현재 범위와 후속 작업

- 궁궐 운영정보는 저장된 예시 데이터이며 실시간 조회가 아닙니다. 공휴일 예외와 임시 운영 변경은 반영하지 않습니다.
- 이동시간은 입력값을 사용합니다. 지도 API나 실시간 교통정보는 연결하지 않았습니다.
- 일정은 당일 기준이며 초기 일정 생성은 최대 5개 장소를 받습니다.
- 추천 근거의 원문 일치 검증은 구현했지만, 모든 추천의 의미적 타당성을 보장하지는 않습니다.
- 후속 작업: LangGraph 워크플로 연결, 데이터 범위 확장, 배포 및 데모 환경 준비.
