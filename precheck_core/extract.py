"""extract.py — 대회 본문에서 평가 구조를 뽑는다.

두 가지 방식
    AI 추출  : Gemini API에 본문과 설정 단계 목록을 주고 JSON으로 받는다.
    데모 모드: 미리 저장한 예시 결과(대회 파일의 demo_extraction)를 그대로 쓴다.
               API 키가 없거나, 한도에 걸렸거나, 호출이 실패해도 시연이 멈추지 않게 하려는 것이다.

AI가 뽑은 근거 문장이 본문에 그대로 있는지 확인해서, 없으면 표시한다(사람이 확인해야 하는 지점).
"""

import json
import re

# Secrets에 GEMINI_MODEL이 없을 때 쓰는 모델.
# Google 모델 문서(2026-11 기준)가 새 프로젝트에 권하는 안정판 둘 중 가벼운 쪽이다.
# gemini-2.5-flash는 "예전에 써 본 사용자만" 쓸 수 있어 새 키에서는 404가 난다.
DEFAULT_MODEL = "gemini-3.5-flash-lite"

PROMPT = """너는 대회 공개 전 검수를 돕는 도우미다. 아래 대회 본문을 읽고 평가 구조를 JSON으로만 답하라.

규칙
1. 평가 단계마다 name, settings_stage_id, scored, methods를 적는다.
2. 점수를 매기지 않는 선발(서류 선발, 코드 검증, 통과/탈락 확인)은 평가가 아니다. scored를 false로 하고 methods는 빈 목록으로 둔다.
3. methods의 method는 "심사위원", "AI", "상호평가", "리더보드" 중 하나다.
   LLM이나 AI가 점수를 매기면 "AI", 참가자끼리 점수를 주거나 투표하면 "상호평가"다.
   참가자가 AI 모델을 만든다는 내용은 평가 방식이 아니다.
4. role은 비율로 합산되면 "weight", 동점 처리처럼 보조로만 쓰이면 "tiebreak"다. weight는 숫자(%)이고, 비율이 없으면 null이다.
5. evidence는 본문 문장을 한 글자도 바꾸지 말고 한 문장 그대로 복사한다.
6. settings_stage_id는 아래 설정 단계 목록에서 같은 단계의 id다. 설정에 없는 단계면 null이다.
7. combined: 둘 이상 단계의 점수를 섞어 최종 점수를 정하는 비율이 있으면 exists를 true로 하고 ratios에 단계별 비율을 적는다.
   한 단계 점수만으로 최종 순위를 정하거나, Public/Private 리더보드 계산 비율처럼 단계 간 합산이 아니면 exists는 false다.

JSON 형식
{{"stages": [{{"name": "...", "settings_stage_id": "S1", "scored": true,
  "methods": [{{"method": "AI", "weight": 50, "role": "weight", "evidence": "..."}}]}}],
 "combined": {{"exists": true, "evidence": "...", "ratios": [{{"stage": "...", "weight": 20}}]}}}}

설정 단계 목록
{stages}

대회 본문
{body}
"""


class ExtractionError(Exception):
    """AI 추출 실패. 화면에서 '자동 추출 실패'로 보여 주고 데모 모드나 사람 확인으로 넘긴다."""


def build_prompt(body: str, settings: dict) -> str:
    stages = "\n".join(f"- {s['id']}: {s['name']}" for s in settings.get("stages", [])) or "- (없음)"
    return PROMPT.format(stages=stages, body=body)


def extract_with_gemini(body: str, settings: dict, api_key: str, model: str) -> dict:
    """Gemini로 평가 구조를 뽑는다. 실패하면 ExtractionError."""
    try:
        from google import genai
        from google.genai import types
    except ImportError as e:  # requirements.txt에 google-genai가 빠졌을 때
        raise ExtractionError("google-genai 패키지가 없습니다.") from e
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents=build_prompt(body, settings),
            config=types.GenerateContentConfig(**generation_options(model)),
        )
        result = json.loads(resp.text)
    except Exception as e:  # 네트워크, 한도 초과, 잘못된 모델 이름, JSON 깨짐을 모두 여기서 받는다
        raise ExtractionError(f"{type(e).__name__}: {str(e)[:200]}") from e
    validate(result)
    return result


def generation_options(model: str) -> dict:
    """모델에 맞는 생성 옵션.

    Gemini 3 이후 모델은 Google 안내대로 temperature를 기본값(1.0)으로 둔다.
    1.0보다 낮추면 같은 말을 되풀이하거나 성능이 떨어질 수 있다고 한다.
    2.x 이하 모델은 결과가 덜 흔들리게 0으로 둔다.
    """
    opts = {"response_mime_type": "application/json"}
    m = re.match(r"(?:models/)?gemini-(\d+)", model or "")
    if m and int(m.group(1)) < 3:
        opts["temperature"] = 0
    return opts


def validate(result: dict) -> None:
    """화면과 대조 단계가 깨지지 않을 만큼만 모양을 확인한다."""
    if not isinstance(result, dict) or not isinstance(result.get("stages"), list):
        raise ExtractionError("응답에 stages 목록이 없습니다.")
    for st in result["stages"]:
        if "name" not in st or not isinstance(st.get("methods", []), list):
            raise ExtractionError("단계 형식이 맞지 않습니다.")
    result.setdefault("combined", {"exists": False, "evidence": "", "ratios": []})


def missing_evidence(result: dict, body: str) -> list:
    """본문에서 그대로 찾을 수 없는 근거 문장 목록. AI가 문장을 바꿔 썼을 가능성이 있다."""
    evs = [m.get("evidence", "") for s in result.get("stages", []) for m in s.get("methods", [])]
    evs.append((result.get("combined") or {}).get("evidence", ""))
    return [e for e in evs if e and e not in body]


def sentences(body: str) -> list:
    """본문을 문장 단위로 나눈다(줄바꿈과 마침표 기준). 제목 줄(##)은 뺀다."""
    out = []
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
    return out


def context(body: str, evidence: str, around: int = 1) -> list:
    """근거 문장 앞뒤 around개 문장을 돌려준다. [(문장, 근거 문장인가)]"""
    sents = sentences(body)
    for i, s in enumerate(sents):
        if evidence and (evidence in s or s in evidence):
            lo, hi = max(0, i - around), min(len(sents), i + around + 1)
            return [(sents[j], j == i) for j in range(lo, hi)]
    return [(evidence, True)] if evidence else []
