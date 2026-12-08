import json
from urllib.request import Request, urlopen
from pydantic import BaseModel

class Recommendation(BaseModel):
    place_id: str | None
    evidence: str

# API 호출을 파이썬에서 수행
def generate_answer(prompt, response_model=Recommendation):
    payload = { # 모델에 보낼 데이터
        "model": "qwen2.5:3b",
        "prompt": prompt,
        "stream": False, # 완성된 답변을 한 번에 받겠다.
        "format": response_model.model_json_schema(),
        "options": {"temperature": 0},
    }

    request = Request(
        "http://localhost:11434/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=300) as response:
        result = json.load(response)

    return response_model.model_validate_json(result["response"])