"""공지 초안: AI 초안 확인과 유형별 틀 대체."""

from precheck_core.check import Card
from precheck_core.notice import NoticeError, build_prompt, check_notice, draft, make_draft

EV = "1차 점수 = LLM AI 평가 점수 × 50% + 심사위원 평가 점수 × 50%"


def card(t="A", ev=EV, stage="1차 서비스 기획서"):
    c = Card.__new__(Card)
    c.type, c.evidence, c.stage_name = t, ev, stage
    return c


def test_demo_mode_uses_template():
    text, source = make_draft(card(), use_ai=False)
    assert source == "유형별 틀"
    assert text == draft(card())


def test_ai_draft_kept_when_it_quotes_evidence():
    good = f'[평가 방식 안내] 1차 서비스 기획서 단계는 화면과 달리 AI 평가가 포함됩니다. "{EV}" 본문 기준으로 준비해 주세요.'
    text, source = make_draft(card(), use_ai=True, writer=lambda c: good)
    assert source == "AI 초안"
    assert text == good


def test_paraphrased_evidence_falls_back():
    bad = "[평가 방식 안내] 1차는 AI와 심사위원이 50%씩 평가합니다."
    text, source = make_draft(card(), use_ai=True, writer=lambda c: bad)
    assert source.startswith("유형별 틀")
    assert text == draft(card())


def test_invented_number_falls_back():
    bad = f'[평가 방식 안내] "{EV}" 결과는 1월 15일에 발표합니다.'
    assert any("숫자" in p for p in check_notice(bad, card()))
    _, source = make_draft(card(), use_ai=True, writer=lambda c: bad)
    assert source.startswith("유형별 틀")


def test_numbers_from_stage_name_are_allowed():
    text = f'[평가 단계 안내] 3차 제출물 평가 단계가 화면에 빠져 있습니다. "{EV}"'
    assert check_notice(text, card(stage="3차 제출물 평가")) == []


def test_numbers_from_settings_are_allowed():
    c = card()
    c.settings_rows = [("심사위원 가중치", "100%", False), ("LLM AI 가중치", "칸 없음", True)]
    text = f'[평가 방식 안내] 대회 화면에는 심사위원 100%로 보이지만 본문은 다릅니다. "{EV}"'
    assert check_notice(text, c) == []
    # 설정값에도 없는 숫자는 여전히 막는다
    assert check_notice(text + " 결과는 7일 뒤 발표합니다.", c)


def test_api_failure_falls_back():
    def fail(c):
        raise NoticeError("429 한도 초과")
    text, source = make_draft(card(), use_ai=True, writer=fail)
    assert text == draft(card())
    assert "429" in source


def test_empty_answer_falls_back():
    _, source = make_draft(card(), use_ai=True, writer=lambda c: "  ")
    assert source.startswith("유형별 틀")


def test_all_types_have_templates_and_prompts():
    from precheck_core.notice import PROBLEMS, TEMPLATES, build_prompt
    for t in "ABCD":
        assert t in TEMPLATES and t in PROBLEMS
        assert EV in build_prompt(card(t))


def test_prompt_keeps_operator_terms_out():
    c = card(t="B")
    c.settings_rows = [("심사위원 가중치", "100%", False), ("상호평가 가중치", "칸 없음", True)]
    prompt = build_prompt(c)
    data = prompt.split("단계 이름:", 1)[1]  # 규칙 부분을 뺀 입력값
    assert "참가자 화면 표시: 심사위원 100%" in data
    assert "칸 없음" not in data and "가중치" not in data and "설정값" not in data
    assert "운영진 화면의 용어" in prompt  # 참가자용 글에 운영 용어를 쓰지 말라는 규칙
