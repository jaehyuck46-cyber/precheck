"""data.py — 가상 대회와 정답표를 읽는다."""

import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load_contests() -> dict:
    """{대회 id: 대회 dict} (V1~V5)"""
    out = {}
    for p in sorted((DATA / "contests").glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        out[c["id"]] = c
    return out


def load_answer_key() -> dict:
    """{(대회 id, 유형): {"mismatch": bool, "severity": str, "trap": bool, "evidence": str, "reason": str}}"""
    out = {}
    with open(DATA / "answer_key.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            out[(r["contest_id"], r["type"])] = {
                "mismatch": r["mismatch"] == "Y",
                "severity": r["severity"],
                "evidence": r["evidence"],
                "reason": r["reason"],
                "trap": r.get("trap") == "Y",  # 경고하면 오탐이 되도록 일부러 넣은 칸
            }
    return out
