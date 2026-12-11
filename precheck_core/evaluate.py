"""evaluate.py — 점검 결과를 정답표와 대회 × 유형 칸 단위로 비교한다.

정밀도 = 띄운 경고 중 정답인 비율, 재현율 = 정답 불일치 중 잡아낸 비율.
"""

from .check import cells

TYPES = "ABCD"


def compare(results: dict, answer_key: dict) -> dict:
    """results: {대회 id: 카드 목록}. 칸별 비교표와 합계를 돌려준다."""
    rows, tp, fp, fn, sev_match, sev_total, trap_fp = [], 0, 0, 0, 0, 0, 0
    for cid, cards in sorted(results.items()):
        got = cells(cards)
        for t in TYPES:
            ans = answer_key.get((cid, t))
            if ans is None:
                continue
            flagged = t in got
            if flagged and ans["mismatch"]:
                tp += 1
                sev_total += 1
                sev_match += got[t] == ans["severity"]
                verdict = "맞음"
            elif flagged:
                fp += 1
                trap_fp += ans.get("trap", False)
                verdict = "오탐(함정)" if ans.get("trap") else "오탐"
            elif ans["mismatch"]:
                fn += 1
                verdict = "놓침"
            else:
                verdict = "맞음(경고 없음)"
            rows.append({
                "대회": cid, "유형": t,
                "정답": f"불일치·{ans['severity']}" if ans["mismatch"] else ("불일치 아님(함정)" if ans.get("trap") else "없음"),
                "점검 결과": f"경고·{got[t]}" if flagged else "없음",
                "판정": verdict,
            })
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {"rows": rows, "tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
            "severity_match": sev_match, "severity_total": sev_total, "trap_fp": trap_fp,
            "traps": sum(1 for (cid, _), a in answer_key.items() if a.get("trap") and cid in results)}
