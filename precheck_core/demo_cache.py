"""demo_cache.py — 데모 모드용으로 미리 계산해 둔 실제 대회 추출 결과를 읽는다.

저장 원칙(dacon 비서 답, 2026-12-11)
    - 대회 본문 전체는 저장소에 넣지 않는다.
    - 대회마다 추출 결과, 근거 문장 몇 줄, 출처 주소, 조회일만 둔다.
    - 3차(2027-01-20)까지 25개 대회를 채운다. 지금은 틀(data/demo_cache/_TEMPLATE.json)과 읽는 코드만 있다.
"""

import json
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "data" / "demo_cache"
REQUIRED = ("contest_id", "title", "source_url", "retrieved_on", "settings", "extraction", "evidence_lines")
MAX_LINES = 8          # 근거 문장은 몇 줄만
MAX_LINE_CHARS = 300   # 한 줄이 너무 길면 본문을 통째로 옮긴 것으로 본다


def validate(item: dict) -> list:
    """문제 목록을 돌려준다. 비어 있으면 통과."""
    errs = [f"'{k}' 없음" for k in REQUIRED if k not in item]
    if "body" in item:
        errs.append("본문 전체(body)는 저장하지 않는다")
    lines = item.get("evidence_lines", [])
    if len(lines) > MAX_LINES:
        errs.append(f"근거 문장이 {len(lines)}줄로 {MAX_LINES}줄을 넘음")
    if any(len(x) > MAX_LINE_CHARS for x in lines):
        errs.append(f"{MAX_LINE_CHARS}자를 넘는 근거 문장이 있음")
    if not str(item.get("source_url", "")).startswith("https://"):
        errs.append("출처 주소가 https로 시작하지 않음")
    for st in item.get("extraction", {}).get("stages", []):
        for m in st.get("methods", []):
            ev = m.get("evidence", "")
            if ev and ev not in lines:
                errs.append(f"'{st.get('name')}' 근거 문장이 evidence_lines에 없음")
    return errs


def load_demo_cache(directory=DIR) -> tuple:
    """({대회 id: 저장 결과}, [문제 메시지]) — 문제가 있는 파일은 빼고 알려 준다."""
    out, problems = {}, []
    for p in sorted(Path(directory).glob("*.json")):
        if p.name.startswith("_"):
            continue
        try:
            item = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            problems.append(f"{p.name}: JSON 오류 ({e})")
            continue
        errs = validate(item)
        if errs:
            problems.append(f"{p.name}: " + "; ".join(errs))
            continue
        out[item["contest_id"]] = item
    return out, problems


def as_contest(item: dict) -> dict:
    """점검 화면이 쓰는 대회 dict 모양으로 바꾼다. 본문 대신 근거 문장을 이어 붙인다."""
    return {
        "id": item["contest_id"], "title": item["title"],
        "note": f"출처 {item['source_url']} (조회 {item['retrieved_on']}). 본문 대신 근거 문장만 저장.",
        "body": "\n".join(item["evidence_lines"]),
        "settings": item["settings"], "demo_extraction": item["extraction"],
    }
