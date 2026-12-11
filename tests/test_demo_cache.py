import json

from precheck_core.check import check
from precheck_core.demo_cache import as_contest, load_demo_cache, validate


def good():
    ev = "본선은 심사위원 70%와 참가자 상호평가 30%로 평가합니다."
    return {
        "contest_id": "x", "title": "예시", "source_url": "https://dacon.io/x", "retrieved_on": "2026-12-11",
        "settings": {"stages": [{"id": "S1", "name": "본선", "weights": {"심사위원": 100}}]},
        "extraction": {"stages": [{"name": "본선", "settings_stage_id": "S1", "scored": True, "methods": [
            {"method": "상호평가", "weight": 30, "role": "weight", "evidence": ev},
            {"method": "심사위원", "weight": 70, "role": "weight", "evidence": ev}]}],
            "combined": {"exists": False, "evidence": "", "ratios": []}},
        "evidence_lines": [ev],
    }


def test_template_skipped_and_empty():
    items, problems = load_demo_cache()
    assert items == {} and problems == []


def test_validate():
    assert validate(good()) == []
    bad = dict(good(), body="전체 본문", evidence_lines=["가" * 301])
    errs = validate(bad)
    assert any("body" in e for e in errs) and any("300자" in e for e in errs)
    assert any("근거 문장이 evidence_lines에 없음" in e for e in errs)


def test_load_and_check(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps(good(), ensure_ascii=False), encoding="utf-8")
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    items, problems = load_demo_cache(tmp_path)
    assert list(items) == ["x"] and len(problems) == 1
    c = as_contest(items["x"])
    assert {k.type for k in check(c["demo_extraction"], c["settings"])} == {"B"}
