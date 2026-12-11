"""ground_truth.py — 25개 대회 정답 목록(불일치 20건)으로 점검 결과를 채점한다.

정답 목록은 2026-12-09 본문·화면 대조로 정해, 프로토타입을 돌리기 전에 고정했다.
외부 판정자의 블라인드 판정(~2026-12-20)이 끝날 때까지 저장소에 올리지 않는다(.gitignore).
앱은 아래 순서로 찾는다. 없으면 가상 대회 5개 정답표로 같은 화면을 예시로 보여 준다.
    1) Streamlit Secrets의 GROUND_TRUTH_25_JSON (JSON 문자열)
    2) 환경 변수 PRECHECK_GROUND_TRUTH가 가리키는 파일
    3) data/ground_truth_25.json (로컬에만 둔다)

대회 본문·설정 원자료는 저장소에 없다. 그래서 채점은 '대회별로 띄운 경고 유형'만 있으면 된다.
화면 문구는 중립적으로 쓴다: "본문 설명과 설정값 불일치(유형 A~D)".

올릴 결과 파일(JSON) 형식. 대회 id를 키로 하고, 값은 아래 셋 중 하나.
    ["A", "D"]                                   띄운 경고 유형 목록
    {"warnings": ["A", "D"]}                     같은 뜻
    {"extraction": {...}, "settings": {...}}     AI 추출 결과와 설정값. check()로 경고를 만든다
추출 결과만 있고 설정값이 없으면 경고를 만들 수 없어, 그 대회는 채점에서 빼고 알려 준다.
"""

import json
import os
from pathlib import Path

from .check import cells, check

TYPES = "ABCD"
PATH = Path(__file__).resolve().parent.parent / "data" / "ground_truth_25.json"


def parse_ground_truth(d: dict) -> dict:
    excl = {k: set(v) for k, v in d.get("exclude", {}).items() if not k.startswith("_")}
    return {
        "contests": list(d["contests"]),
        "positives": {k: set(v) for k, v in d["positives"].items()},
        "exclude": excl,
        "exclude_reason": d.get("exclude", {}).get("_이유", ""),
        "types": d.get("_유형", {}),
    }


def load_ground_truth(path=None):
    """정답 목록을 읽는다. 파일이 없으면 None."""
    p = Path(path or os.environ.get("PRECHECK_GROUND_TRUTH") or PATH)
    if not p.exists():
        return None
    return parse_ground_truth(json.loads(p.read_text(encoding="utf-8")))


def from_answer_key(answer_key: dict) -> dict:
    """가상 대회 정답표({(대회, 유형): {...}})를 같은 모양으로 바꾼다. 25개 대회 목록이 없을 때 예시용."""
    contests = sorted({cid for cid, _ in answer_key})
    pos = {}
    for (cid, t), a in answer_key.items():
        if a["mismatch"]:
            pos.setdefault(cid, set()).add(t)
    return {"contests": contests, "positives": pos, "exclude": {}, "exclude_reason": "", "types": {}}


def label(t: str, truth: bool) -> str:
    return f"본문 설명과 설정값 불일치(유형 {t})" if truth else "불일치 없음"


def template(gt: dict) -> dict:
    """올릴 결과 파일의 빈 틀: 대회 25개, 경고 없음."""
    return {cid: [] for cid in gt["contests"]}


def parse_results(data: dict, gt: dict) -> dict:
    """올린 JSON → {"warned": {대회 id: 경고 유형 set}, "missing": [...], "unknown": [...], "errors": [...]}"""
    if not isinstance(data, dict):
        raise ValueError("결과 파일은 대회 id를 키로 하는 JSON 객체여야 합니다.")
    warned, errors = {}, []
    known = set(gt["contests"])
    for cid, v in data.items():
        if cid.startswith("_") or cid not in known:
            continue
        if isinstance(v, dict) and "warnings" in v:
            v = v["warnings"]
        if isinstance(v, list):
            bad = [t for t in v if t not in TYPES]
            if bad:
                errors.append(f"{cid}: 모르는 유형 {bad}")
                continue
            warned[cid] = set(v)
        elif isinstance(v, dict) and "extraction" in v:
            if "settings" not in v:
                errors.append(f"{cid}: 설정값이 없어 경고를 만들 수 없음")
                continue
            try:
                warned[cid] = set(cells(check(v["extraction"], v["settings"])))
            except (KeyError, TypeError, AttributeError) as e:
                errors.append(f"{cid}: 추출 결과 형식 오류 ({e})")
        else:
            errors.append(f"{cid}: 형식을 알 수 없음")
    return {
        "warned": warned,
        "missing": [c for c in gt["contests"] if c not in warned and not any(e.startswith(c + ":") for e in errors)],
        "unknown": [c for c in data if not c.startswith("_") and c not in known],
        "errors": errors,
    }


def score(warned: dict, gt: dict) -> dict:
    """대회 × 유형 칸 단위로 채점. 결과가 없는 대회는 채점에서 뺀다(경고 없음으로 치지 않는다)."""
    rows, tp, fp, fn, skipped = [], 0, 0, 0, 0
    for cid in gt["contests"]:
        if cid not in warned:
            continue
        pos = gt["positives"].get(cid, set())
        for t in TYPES:
            if t in gt["exclude"].get(cid, set()):
                skipped += 1
                continue
            flagged, truth = t in warned[cid], t in pos
            if flagged and truth:
                tp += 1
                verdict = "맞음"
            elif flagged:
                fp += 1
                verdict = "오탐"
            elif truth:
                fn += 1
                verdict = "놓침"
            else:
                continue  # 경고도 정답도 없는 칸은 표에 넣지 않는다
            rows.append({"대회": cid, "유형": t, "정답": label(t, truth),
                         "점검 결과": "경고" if flagged else "경고 없음", "판정": verdict, "오탐 원인": ""})
    total_pos = sum(len(gt["positives"].get(c, set()) - gt["exclude"].get(c, set())) for c in warned)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / total_pos if total_pos else None
    return {"rows": rows, "tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
            "positives": total_pos, "scored_contests": len(warned), "skipped_cells": skipped,
            "recall_target_met": recall is not None and recall >= 0.95,
            "precision_target_met": precision is not None and precision >= 0.90}
