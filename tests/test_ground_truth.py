"""정답 목록 채점 테스트. 실제 25개 대회 목록은 저장소에 없으므로 같은 모양의 가짜 목록을 쓴다."""

import json

import pytest

from precheck_core.data import load_answer_key, load_contests
from precheck_core.ground_truth import (PATH, from_answer_key, load_ground_truth, parse_ground_truth,
                                        parse_results, score, template)

# 가짜 대회 25개, 불일치 20건, 제외 1칸 (실제 목록과 같은 규모)
FAKE = {
    "contests": [f"c{i:02d}" for i in range(25)],
    "exclude": {"c06": ["D"], "_이유": "예시 제외"},
    "positives": {"c00": ["A", "B", "D"], "c01": ["C"], "c02": ["D"], "c03": ["D"], "c04": ["D"],
                  "c05": ["D"], "c07": ["D"], "c08": ["D"], "c09": ["D"], "c10": ["B", "D"],
                  "c11": ["C", "D"], "c12": ["A"], "c13": ["C"], "c14": ["B"], "c15": ["B", "D"]},
}


def gt():
    return parse_ground_truth(FAKE)


def test_counts():
    g = gt()
    assert len(g["contests"]) == 25
    assert sum(len(v) for v in g["positives"].values()) == 20
    assert g["exclude"] == {"c06": {"D"}}


def test_perfect_and_empty():
    g = gt()
    perfect = {c: sorted(g["positives"].get(c, set())) for c in g["contests"]}
    r = score(parse_results(perfect, g)["warned"], g)
    assert (r["tp"], r["fp"], r["fn"], r["precision"], r["recall"]) == (20, 0, 0, 1.0, 1.0)
    assert r["rows"][0]["정답"] == "본문 설명과 설정값 불일치(유형 A)"
    r = score(parse_results(template(g), g)["warned"], g)
    assert (r["tp"], r["fp"], r["fn"], r["precision"]) == (0, 0, 20, None)


def test_thresholds_on_20():
    """재현율 95% = 19건 이상, 정밀도 90% = 19건 맞힐 때 오탐 2건 이하."""
    g = gt()
    pred = {c: sorted(g["positives"].get(c, set())) for c in g["contests"]}
    pred["c02"] = []                 # 1건 놓침 → 19/20
    pred["c12"] = ["A", "B"]         # 오탐 1
    pred["c14"] = ["B", "C"]         # 오탐 2
    r = score(parse_results(pred, g)["warned"], g)
    assert (r["tp"], r["fp"], r["fn"]) == (19, 2, 1)
    assert r["recall_target_met"] and r["precision_target_met"]  # 95%, 90.5%
    pred["c12"] = ["A", "B", "C"]    # 오탐 3 → 19/22 = 86%
    r = score(parse_results(pred, g)["warned"], g)
    assert not r["precision_target_met"]
    assert [x["정답"] for x in r["rows"] if x["판정"] == "오탐"][0] == "불일치 없음"


def test_excluded_cell_and_formats():
    g = gt()
    d = {"c06": {"warnings": ["D"]}, "c12": {"extraction": {"stages": []}},
         "not-a-contest": ["A"], "c14": ["X"]}
    p = parse_results(d, g)
    assert p["unknown"] == ["not-a-contest"]
    assert len(p["errors"]) == 2
    r = score(p["warned"], g)
    assert (r["tp"], r["fp"], r["skipped_cells"]) == (0, 0, 1)  # 제외 칸은 오탐으로 안 셈
    assert "c12" not in p["missing"]


def test_extraction_with_settings():
    g = gt()
    v1 = load_contests()["V1"]  # V1 데모 추출은 A·B·C 경고를 만든다
    p = parse_results({"c00": {"extraction": v1["demo_extraction"], "settings": v1["settings"]}}, g)
    assert p["warned"]["c00"] == {"A", "B", "C"}
    assert (lambda r: (r["tp"], r["fp"], r["fn"]))(score(p["warned"], g)) == (2, 1, 1)


def test_missing_file_and_virtual_fallback(tmp_path):
    assert load_ground_truth(tmp_path / "none.json") is None
    f = tmp_path / "gt.json"
    f.write_text(json.dumps(FAKE), encoding="utf-8")
    assert len(load_ground_truth(f)["contests"]) == 25
    v = from_answer_key(load_answer_key())
    assert len(v["contests"]) == 5 and sum(len(x) for x in v["positives"].values()) == 11
    demo = {cid: c["demo_extraction"] for cid, c in load_contests().items()}
    results = {cid: {"extraction": ex, "settings": load_contests()[cid]["settings"]} for cid, ex in demo.items()}
    r = score(parse_results(results, v)["warned"], v)
    assert (r["tp"], r["fp"], r["fn"]) == (11, 0, 0)


@pytest.mark.skipif(not PATH.exists(), reason="실제 25개 대회 정답 목록은 로컬에만 있다")
def test_real_list_shape():
    g = load_ground_truth()
    assert len(g["contests"]) == 25 and sum(len(v) for v in g["positives"].values()) == 20
