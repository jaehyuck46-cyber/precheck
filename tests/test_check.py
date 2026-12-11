"""데모 모드(정답대로 적은 예시 결과)로 대조 규칙이 정답표를 그대로 재현하는지 확인한다.

이 테스트는 대조 규칙(check.py)의 확인이지 AI 정확도 측정이 아니다.
AI 정확도는 앱의 '정답표 비교' 탭에서 AI 추출 모드로 따로 잰다.
"""

from precheck_core.check import check, cells
from precheck_core.data import load_answer_key, load_contests
from precheck_core.evaluate import compare
from precheck_core.extract import context, missing_evidence
from precheck_core.notice import draft
from precheck_core.widget import preview_rows

CONTESTS = load_contests()
KEY = load_answer_key()


def test_five_contests_and_twenty_cells():
    assert sorted(CONTESTS) == ["V1", "V2", "V3", "V4", "V5"]
    assert len(KEY) == 20


def test_demo_extraction_reproduces_answer_key():
    results = {cid: check(c["demo_extraction"], c["settings"]) for cid, c in CONTESTS.items()}
    r = compare(results, KEY)
    assert (r["tp"], r["fp"], r["fn"]) == (11, 0, 0)
    assert r["severity_match"] == r["severity_total"] == 11
    assert (r["trap_fp"], r["traps"]) == (0, 6)


def test_answer_key_counts():
    mism = [k for k, a in KEY.items() if a["mismatch"]]
    assert len(mism) == 11
    assert sum(KEY[k]["severity"] == "낮음" for k in mism) == 3
    assert all(not a["mismatch"] for a in KEY.values() if a["trap"])


def test_unscored_selection_is_not_warned():
    # V4 1차 서류 선발은 화면에 심사위원 100%로 보이지만 점수를 매기지 않으므로 경고하지 않는다.
    got = cells(check(CONTESTS["V4"]["demo_extraction"], CONTESTS["V4"]["settings"]))
    assert set(got) == {"B", "D"}


def test_tiebreak_peer_vote_is_low():
    got = cells(check(CONTESTS["V5"]["demo_extraction"], CONTESTS["V5"]["settings"]))
    assert got == {"A": "낮음", "B": "낮음", "C": "높음"}


def test_clean_contest_has_no_cards():
    assert check(CONTESTS["V3"]["demo_extraction"], CONTESTS["V3"]["settings"]) == []


def test_fixing_d_by_adding_stage_removes_card():
    c = CONTESTS["V2"]
    cards = check(c["demo_extraction"], c["settings"])
    d = next(x for x in cards if x.type == "D")
    fixed = {"stages": c["settings"]["stages"] + [d.fix_stage]}
    extraction = dict(c["demo_extraction"])
    extraction["stages"] = [dict(s, settings_stage_id=d.fix_stage["id"]) if s["name"] == d.stage_name else s
                            for s in extraction["stages"]]
    assert "D" not in cells(check(extraction, fixed))


def test_evidence_found_and_context():
    for c in CONTESTS.values():
        assert missing_evidence(c["demo_extraction"], c["body"]) == []
    ctx = context(CONTESTS["V1"]["body"], "1차 기획서 평가는 LLM AI 평가 점수 × 50%와 심사위원 평가 점수 × 50%를 합산합니다.")
    assert [hit for _, hit in ctx] == [False, True, False]


def test_widget_and_notice():
    assert preview_rows(CONTESTS["V1"]["settings"])[0] == ("1차 기획서", "심사위원 100%")
    card = check(CONTESTS["V1"]["demo_extraction"], CONTESTS["V1"]["settings"])[0]
    assert card.evidence in draft(card)
