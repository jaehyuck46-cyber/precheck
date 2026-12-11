"""widget.py — 참가자 화면(단계별 평가 비율 위젯)을 설정값으로 흉내 낸다.

관찰된 규칙을 그대로 따른다: 위젯은 설정의 가중치 칸만 그린다. 본문 내용은 반영하지 않는다.
실제 데이커 위젯의 모양은 재현하지 않고 표로만 보여 준다.
"""


def preview_rows(settings: dict) -> list:
    """[(단계 이름, 화면에 보이는 비율 문구)]"""
    rows = []
    for s in settings.get("stages", []):
        weights = s.get("weights", {})
        text = " + ".join(f"{k} {v}%" for k, v in weights.items()) if weights else "비율 표시 없음"
        rows.append((s["name"], text))
    return rows
