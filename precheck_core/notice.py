"""notice.py — 공지를 고른 카드의 안내문 초안을 만든다.

두 가지 방식
    AI 초안  : AI 추출 모드에서 Gemini가 카드(유형·단계·근거 문장)를 받아 2~4문장 초안을 쓴다.
    유형별 틀: 데모 모드이거나, AI 호출이 실패했거나, AI 초안이 아래 확인을 통과하지 못하면
               유형(A~D)별 고정 틀에 본문 근거 문장을 끼워 넣는다.

AI가 규칙을 바꿔 말하지 못하게 두 가지를 확인한다.
    1. 본문 근거 문장이 초안 안에 한 글자도 바뀌지 않고 들어 있어야 한다.
    2. 초안에 나온 숫자는 모두 근거 문장, 단계 이름, 화면 설정값에 있는 숫자여야 한다.
어느 쪽이든 어기면 AI 초안을 버리고 유형별 틀을 쓴다.
어느 방식이든 운영진이 화면에서 고쳐 쓴 뒤 등록하는 것을 전제로 한다.
"""

import re

TEMPLATES = {
    "A": "[평가 방식 안내] {stage} 단계의 평가 비율이 대회 화면에 심사위원 100%로 보이지만, 실제 평가는 대회 안내 본문과 같습니다. \"{evidence}\" 참가자 여러분은 본문 기준으로 준비해 주세요.",
    "B": "[평가 방식 안내] {stage} 단계에는 참가자 상호평가가 포함됩니다. 대회 화면에는 심사위원 100%로 보이지만, 실제 평가는 다음과 같습니다. \"{evidence}\" 상호평가 참여 방법과 일정은 따로 안내하겠습니다.",
    "C": "[최종 순위 산정 안내] 대회 화면에는 단계별 비율만 보이고 최종 합산 비율은 보이지 않습니다. 최종 순위는 다음 기준으로 정합니다. \"{evidence}\"",
    "D": "[평가 단계 안내] 대회 화면에 {stage} 단계가 빠져 있습니다. 이 단계도 평가에 포함됩니다. \"{evidence}\"",
}

PROBLEMS = {
    "A": "본문에는 AI(LLM) 평가가 있는데 참가자 화면에는 이 단계가 심사위원 100%로 보인다.",
    "B": "본문에는 참가자 상호평가가 있는데 참가자 화면에는 이 단계가 심사위원 100%로 보인다.",
    "C": "본문에는 여러 단계 점수를 합산하는 최종 비율이 있는데 참가자 화면에는 보이지 않는다.",
    "D": "본문에는 이 평가 단계가 있는데 참가자 화면의 단계별 평가 비율에는 빠져 있다.",
}

PROMPT = """너는 대회 운영진이 참가자에게 올릴 공지 초안을 쓰는 도우미다.
아래 불일치를 참가자에게 알리는 공지를 한국어 2~4문장으로 써라.

규칙
1. 첫 줄은 [대괄호 제목]으로 시작한다.
2. 본문 근거 문장을 큰따옴표 안에 한 글자도 바꾸지 말고 그대로 넣는다.
3. 근거 문장에 없는 비율, 날짜, 점수, 일정, 새 규칙을 만들지 않는다. 숫자는 근거 문장, 단계 이름, 참가자 화면 표시에 있는 것만 쓴다.
4. 참가자가 무엇을 기준으로 준비하면 되는지 한 문장으로 알려 준다.
5. 참가자가 읽는 글이다. '설정값', '가중치 칸', '칸 없음', '설정 오류'처럼 운영진 화면의 용어나 설정 항목 이름은 쓰지 않는다. 참가자 화면에 보이는 것과 본문 기준만 말한다.
6. 공지 문장만 답하고 다른 설명은 붙이지 않는다.

단계 이름: {stage}
문제: {problem}
참가자 화면 표시: {settings}
본문 근거 문장: {evidence}
"""

NUMBER = re.compile(r"\d+(?:\.\d+)?")


class NoticeError(Exception):
    """AI 초안 실패. 유형별 틀로 바꾼다."""


def draft(card) -> str:
    """유형별 틀 초안."""
    return TEMPLATES[card.type].format(stage=card.stage_name, evidence=card.evidence)


def build_prompt(card) -> str:
    # 운영진 화면의 설정 항목 이름('… 가중치', '칸 없음')은 넘기지 않는다. 참가자가 실제로 보는 값만 넘긴다.
    rows = getattr(card, "settings_rows", None) or []
    shown = [f"{k.removesuffix(' 가중치')} {v}" for k, v, missing in rows if k.endswith(" 가중치") and not missing]
    settings = ", ".join(shown) or "없음"
    return PROMPT.format(stage=card.stage_name, problem=PROBLEMS[card.type], settings=settings,
                         evidence=card.evidence)


def check_notice(text: str, card) -> list:
    """AI 초안이 규칙을 바꿔 말했는지 확인한다. 문제 목록을 돌려주고, 비어 있으면 통과."""
    problems = []
    if not text or not text.strip():
        return ["초안이 비어 있습니다."]
    if card.evidence and card.evidence.strip() not in text:
        problems.append("본문 근거 문장이 그대로 들어 있지 않습니다.")
    # 쓸 수 있는 숫자: 근거 문장, 단계 이름, 화면에 보이는 설정값(예: '심사위원 100%')
    sources = [card.evidence or "", card.stage_name or ""]
    sources += [str(value) for _, value, _ in (getattr(card, "settings_rows", None) or [])]
    allowed = set().union(*(NUMBER.findall(s) for s in sources))
    extra = sorted(set(NUMBER.findall(text)) - allowed)
    if extra:
        problems.append("근거 문장과 설정값에 없는 숫자가 있습니다: " + ", ".join(extra))
    return problems


def draft_with_gemini(card, api_key: str, model: str) -> str:
    """Gemini로 공지 초안을 쓴다. 호출이 실패하면 NoticeError. 내용 확인은 make_draft가 한다."""
    try:
        from google import genai
    except ImportError as e:
        raise NoticeError("google-genai 패키지가 없습니다.") from e
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model=model, contents=build_prompt(card))
        text = (resp.text or "").strip()
    except Exception as e:  # 네트워크, 한도 초과, 잘못된 모델 이름
        raise NoticeError(f"{type(e).__name__}: {str(e)[:200]}") from e
    return text


def make_draft(card, use_ai: bool, api_key: str = "", model: str = "", writer=None) -> tuple:
    """(초안, 출처 표시)를 돌려준다. 출처 표시는 화면에 그대로 보여 준다.

    writer는 테스트에서 Gemini 대신 넣는 함수다(card -> str, 실패하면 NoticeError).
    """
    if not use_ai:
        return draft(card), "유형별 틀"
    write = writer or (lambda c: draft_with_gemini(c, api_key, model))
    try:
        text = write(card)
    except NoticeError as e:
        return draft(card), f"유형별 틀 (AI 초안 실패: {e})"
    problems = check_notice(text, card)
    if problems:
        return draft(card), "유형별 틀 (AI 초안이 확인을 통과하지 못함: " + " ".join(problems) + ")"
    return text, "AI 초안"
