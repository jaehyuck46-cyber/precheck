"""ground_truth.py — 25개 대회 정답 목록(불일치 20건)으로 점검 결과를 채점한다.

정답 목록은 2026-12-09 본문·화면 대조로 정해, 프로토타입을 돌리기 전에 고정했다.
대회 본문·설정 원자료는 저장소에 없다. 그래서 채점은 '대회별로 띄운 경고 유형'만 있으면 된다.

올릴 결과 파일(JSON) 형식. 대회 id를 키로 하고, 값은 아래 셋 중 하나.
    ["A", "D"]                                   띄운 경고 유형 목록
    {"warnings": ["A", "D"]}                     같은 뜻
    {"extraction": {...}, "settings": {...}}     AI 추출 결과와 설정값. check()로 경고를 만든다
추출 결과만 있고 설정값이 없으면 경고를 만들 수 없어, 그 대회는 채점에서 빼고 알려 준다.
"""

import json
from pathlib import Path

from .check import cells, check

TYPES = "ABCD"
PATH = Path(__file__).resolve().parent.parent / "data" / "ground_truth_25.json"


def load_ground_truth(path=PATH) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    excl = {k: set(v) for k, v in d.get("exclude", {}).items() if not k.startswith("_")}
    return {
        "contests": list(d["contests"]),
        "positives": {k: set(v) for k, v in d["positives"].items()},
        "exclude": excl,
        "exclude_reason": d.get("exclude", {}).get("_이유", ""),
        "types": d.get("_유형", {}),
    }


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
            rows.append({"대회": cid, "유형": t, "판정": verdict, "오탐 원인": ""})
    total_pos = sum(len(gt["positives"].get(c, set()) - gt["exclude"].get(c, set())) for c in warned)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / total_pos if total_pos else None
    return {"rows": rows, "tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
            "positives": total_pos, "scored_contests": len(warned), "skipped_cells": skipped,
            "recall_target_met": recall is not None and recall >= 0.95,
            "precision_target_met": precision is not None and precision >= 0.90}
