"""check.py — AI가 뽑은 본문 평가 구조를 설정값과 대조해 경고 카드를 만든다. (AI 없이 규칙으로만 동작)

입력
    extraction : 본문에서 뽑은 평가 구조 (extract.py가 만들거나, 데모 모드면 미리 저장한 예시 결과)
    settings   : 운영진이 입력한 설정값 {"stages": [{"id", "name", "weights": {"심사위원": 100}}]}

경고 유형 (기획서와 같은 A~D)
    A  AI 평가가 화면에 안 보임
    B  상호평가가 심사위원 100%로 보임
    C  단계 간 합산 비율이 화면에 안 보임
    D  평가 단계가 화면에서 빠짐

전제 (가정, [확인 필요])
    - 화면(위젯)은 설정의 가중치 칸만 그린다. 설정에 "AI"나 "상호평가" 칸이 없으면 화면에도 없다.
    - 설정에는 단계 간 합산 비율을 넣을 칸이 없다(settings["combined_ratio"]가 있으면 있다고 본다).
    - 점수를 매기지 않는 선발(서류 선발, 코드 검증)은 평가가 아니라서 경고하지 않는다.
"""

from dataclasses import dataclass, field

TYPE_NAMES = {
    "A": "AI 평가 미표시",
    "B": "상호평가가 심사위원 100%로 표시",
    "C": "단계 간 합산 비율 미표시",
    "D": "평가 단계가 화면에서 누락",
}

# 심각도 기준(기획서): 이 화면만 믿은 참가자가 준비 내용·제출 형식·제출 시점·참가 형태 중
# 하나를 다르게 하는가. 아래 문구는 규칙이 매긴 기본값의 이유이고, 최종 판단은 운영진이 한다.
SEVERITY_REASON = {
    ("A", "weight"): "AI가 점수를 매긴다는 걸 모르면 참가자는 AI가 읽기 좋은 문서 형식을 준비하지 않는다(준비 내용).",
    ("A", "tiebreak"): "AI 점수가 동점일 때만 쓰여, 화면에 없어도 참가자가 준비를 바꿀 가능성이 낮다.",
    ("B", "weight"): "다른 팀을 평가해야 한다는 걸 모르면 참여 의무를 놓친다(참가 형태).",
    ("B", "tiebreak"): "상호평가가 동점일 때만 쓰여 영향이 작다.",
    ("C", "weight"): "단계별 비중을 모르면 어느 단계에 힘을 줄지가 달라진다(준비 내용).",
    ("D", "weight"): "추가 평가 단계를 모르면 제출·발표 일정과 참석 여부가 달라진다(제출 시점·참가 형태).",
}


@dataclass
class Card:
    id: str                 # 예: "A-S1"
    type: str               # A~D
    severity: str           # "높음" / "낮음"
    stage_name: str
    evidence: str           # 본문 근거 문장
    settings_rows: list     # 설정값 표 [(항목, 값, 칸 없음 여부)]
    fixable: bool           # 설정만 바꿔서 고칠 수 있는가
    fix_hint: str
    reason: str             # 심각도 판단 근거
    fix_stage: dict = field(default_factory=dict)  # 수정(D)일 때 설정에 더할 단계


def _settings_rows(stage, method_needed=None):
    rows = [(f"{k} 가중치", f"{v}%", False) for k, v in (stage or {}).get("weights", {}).items()]
    if method_needed:
        rows.append((f"{method_needed} 가중치", "칸 없음", True))
    if stage is None:
        rows.append(("단계", "설정에 없음", True))
    return rows


def check(extraction: dict, settings: dict) -> list:
    """경고 카드 목록을 돌려준다. 높음 카드가 먼저 온다."""
    stages = {s["id"]: s for s in settings.get("stages", [])}
    cards = []

    for st in extraction.get("stages", []):
        if not st.get("scored", True):
            continue  # 점수를 매기지 않는 선발은 평가가 아니다
        sid = st.get("settings_stage_id")
        stage = stages.get(sid)
        if stage is None:
            ev = st["methods"][0]["evidence"] if st.get("methods") else st.get("evidence", "")
            weights = {m["method"]: m["weight"] for m in st.get("methods", []) if m.get("weight")}
            cards.append(Card(
                id=f"D-{st['name']}", type="D", severity="높음", stage_name=st["name"], evidence=ev,
                settings_rows=_settings_rows(None),
                fixable=True,
                fix_hint=f"설정에 '{st['name']}' 단계를 추가하면 참가자 화면에 표시됩니다.",
                reason=SEVERITY_REASON[("D", "weight")],
                fix_stage={"id": f"ADD-{st['name']}", "name": st["name"], "weights": weights},
            ))
            continue
        weights = stage.get("weights", {})
        for m in st.get("methods", []):
            method = m.get("method")
            if method in weights:
                continue
            if method == "AI":
                t = "A"
            elif method == "상호평가":
                t = "B"
            else:
                continue  # 심사위원·리더보드인데 칸이 없는 경우는 A~D 밖이라 이번 범위에서 다루지 않는다
            role = m.get("role", "weight")
            cards.append(Card(
                id=f"{t}-{sid}", type=t, severity="높음" if role == "weight" else "낮음",
                stage_name=stage["name"], evidence=m.get("evidence", ""),
                settings_rows=_settings_rows(stage, method),
                fixable=False,
                fix_hint=f"설정에 '{method}' 가중치를 넣을 칸이 없어 설정만으로는 고칠 수 없습니다. 공지로 안내하세요.",
                reason=SEVERITY_REASON[(t, role)],
            ))

    combined = extraction.get("combined") or {}
    if combined.get("exists") and len(combined.get("ratios", [])) >= 2 and not settings.get("combined_ratio"):
        ratio_text = ", ".join(f"{r['stage']} {r['weight']}%" for r in combined["ratios"])
        cards.append(Card(
            id="C-final", type="C", severity="높음", stage_name="최종 순위", evidence=combined.get("evidence", ""),
            settings_rows=[("단계 간 합산 비율", "칸 없음", True), ("본문의 비율", ratio_text, False)],
            fixable=False,
            fix_hint="설정에 단계 간 합산 비율 칸이 없어 설정만으로는 고칠 수 없습니다. 공지로 안내하세요.",
            reason=SEVERITY_REASON[("C", "weight")],
        ))

    cards.sort(key=lambda c: (c.severity != "높음", c.type))
    return cards


def cells(cards: list) -> dict:
    """대회 × 유형 칸 단위로 묶는다. {유형: 심각도}. 같은 유형이 여러 장이면 높음을 우선한다."""
    out = {}
    for c in cards:
        if out.get(c.type) != "높음":
            out[c.type] = c.severity
    return out
