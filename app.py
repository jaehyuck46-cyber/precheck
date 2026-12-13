# app.py — 룰싱크 프로토타입: 대회 공개 전에 본문·설정·참가자 화면이 서로 맞는지 점검한다.
#
# 흐름 (기획서의 핵심 기능 3개)
#   ① AI가 본문에서 평가 구조를 뽑는다 (precheck_core/extract.py)
#   ② 규칙이 설정·참가자 화면과 대조해 경고 카드를 만든다 (precheck_core/check.py)
#   ③ 운영진이 카드마다 수정·무시·공지 중 하나를 고르고, 높음 카드가 다 처리돼야 공개할 수 있다 (이 파일)
#
# 외부 API(Gemini)가 실패하거나 키가 없으면 데모 모드(미리 저장한 예시 결과)로 시연한다.
# "공개"와 "공지 등록"은 시연용이다. 실제 대회 페이지에는 아무것도 보내지 않는다.

import csv
import html
import io
import json
import statistics
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from precheck_core.check import TYPE_NAMES, check
from precheck_core.data import load_answer_key, load_contests
from precheck_core.evaluate import compare
from precheck_core.ground_truth import (from_answer_key, load_ground_truth, parse_ground_truth, parse_results,
                                        score as score_gt, template as gt_template)
from precheck_core.extract import DEFAULT_MODEL, ExtractionError, context, extract_with_gemini, missing_evidence
from precheck_core.notice import make_draft
from precheck_core.widget import preview_rows
from ui_style import CSS, SEVERITY_CLASS, esc, heading, pill, rows, status

# keepalive 스크립트가 이 문구가 화면에 보이는지로 "앱이 깨어 있다"를 판단한다.
# 바꾸면 scripts/keepalive.py의 APP_TITLE도 같이 바꿔야 한다.
APP_TITLE = "룰싱크"

# Secrets에 GEMINI_MODEL이 없을 때 쓰는 모델 이름(precheck_core/extract.py에서 정한다).
# 2.5 모델은 새 사용자에게 막혀 404가 났다(2026-12-11). 바꿀 때는 코드 대신 Secrets의 GEMINI_MODEL을 고친다.

KST = ZoneInfo("Asia/Seoul")
DEMO = "데모 모드 (미리 저장한 예시 결과)"
AI = "AI 추출 (Gemini)"
CUSTOM = "직접 입력"

st.set_page_config(page_title=APP_TITLE, layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
st.title(APP_TITLE, anchor=False)
st.caption("대회를 공개하기 전에 본문·설정·참가자 화면이 서로 맞는지 점검합니다.")

CONTESTS = load_contests()
ANSWER_KEY = load_answer_key()


def secret(name: str) -> str:
    """Secrets 값. 로컬에 secrets.toml이 없으면 st.secrets 접근 자체가 오류를 내서 빈 문자열로 돌린다."""
    try:
        return str(st.secrets.get(name, "") or "")
    except Exception:
        return ""


API_KEY = secret("GEMINI_API_KEY")
MODEL = secret("GEMINI_MODEL").strip() or DEFAULT_MODEL

# ---------------------------------------------------------------- 사이드바
with st.sidebar:
    st.markdown(heading("점검 설정"), unsafe_allow_html=True)
    modes = [DEMO, AI] if API_KEY else [DEMO]
    mode = st.radio("실행 방식", modes, help="데모 모드는 API를 부르지 않고 미리 저장한 결과를 씁니다.")
    if not API_KEY:
        st.caption("Gemini 키가 없어 데모 모드만 쓸 수 있습니다.")
    else:
        st.caption(f"키 확인됨 · 모델 {MODEL}")
    options = list(CONTESTS) + [CUSTOM]
    choice = st.selectbox("점검할 대회", options, key="contest",
                          format_func=lambda k: CONTESTS[k]["title"] if k in CONTESTS else k)
    start = st.button("점검 시작", type="primary", width="stretch")
    st.divider()
    st.caption("V1~V5는 정답을 미리 정해 둔 가상 대회입니다.")
    st.caption(f"현재 시각: {datetime.now(KST):%Y-%m-%d %H:%M} (KST)")


def run_check(title: str, body: str, settings: dict, demo_extraction, mode: str) -> dict:
    """점검 한 번. 결과를 session_state에 넣을 dict로 돌려준다."""
    warn = None
    started = time.time()  # 점검 1회 시간 측정 시작 (점검 시작을 누른 순간)
    with st.status("점검 중", expanded=True) as status:
        st.write("1/3 대회 본문과 설정을 읽었습니다.")
        if mode == AI:
            st.write("2/3 AI가 본문에서 평가 구조를 뽑는 중입니다.")
            try:
                extraction = extract_with_gemini(body, settings, API_KEY, MODEL)
                source = "AI 추출"
            except ExtractionError as e:
                if demo_extraction is None:
                    status.update(label="자동 추출 실패", state="error")
                    st.error(f"자동 추출에 실패했습니다. 직접 입력한 대회는 저장된 예시 결과가 없어 데모 모드로 바꿀 수 없습니다. ({e})")
                    return None
                extraction, source = demo_extraction, "예시 결과"
                warn = f"자동 추출에 실패해 데모 모드(미리 저장한 예시 결과)로 바꿨습니다. ({e})"
        else:
            st.write("2/3 미리 저장한 예시 결과를 불러왔습니다.")
            if demo_extraction is None:
                status.update(label="예시 결과 없음", state="error")
                st.error("직접 입력한 대회는 예시 결과가 없어 AI 추출 모드로만 점검할 수 있습니다.")
                return None
            extraction, source = demo_extraction, "예시 결과"
        st.write("3/3 설정·참가자 화면과 대조했습니다.")
        status.update(label="점검 완료", state="complete", expanded=False)
    cards = check(extraction, settings)
    result = {
        "started": started, "auto_seconds": round(time.time() - started, 1), "total_seconds": None,
        "mode": mode,
        "title": title, "body": body, "settings": json.loads(json.dumps(settings)),
        "extraction": extraction, "source": source, "warn": warn,
        "cards": cards, "missing": missing_evidence(extraction, body),
        "decisions": {}, "opened": {}, "selected": None, "published": False,
        # 점검마다 새 id. 카드 위젯 key에 넣어, 새 점검에서 이전 점검의 입력값(공지 초안 등)이 남지 않게 한다.
        "id": uuid.uuid4().hex[:8],
    }
    if not cards:  # 경고가 없으면 사람이 판정할 것이 없어 자동 점검이 끝나면 점검 1회도 끝난다
        finish_check(result)
    return result


def finish_check(run: dict) -> None:
    """모든 카드를 처리한 순간 점검 1회 시간(점검 시작~마지막 판정)을 기록한다. 처음 한 번만 센다."""
    if run["total_seconds"] is not None:
        return
    run["total_seconds"] = round(time.time() - run["started"], 1)
    st.session_state.setdefault("check_log", []).append({
        "대회": run["title"], "실행 방식": run["mode"], "카드 수": len(run["cards"]),
        "자동 점검(초)": run["auto_seconds"], "처음부터 끝까지(초)": run["total_seconds"],
        "끝난 시각": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
    })


def ai_badge(source: str) -> str:
    return "AI 추출" if source == "AI 추출" else "예시 결과"


# ---------------------------------------------------------------- 탭 1: 공개 전 점검
tab_check, tab_eval, tab_data = st.tabs(["공개 전 점검", "정답표 비교", "가상 대회 보기"])

with tab_check:
    if choice == CUSTOM:
        sample = CONTESTS["V1"]
        with st.container(border=True, key="panel-input"):
            st.markdown(heading("직접 입력한 대회"), unsafe_allow_html=True)
            body_in = st.text_area("대회 본문", height=220, placeholder="대회 안내 본문을 붙여 넣으세요.")
            settings_in = st.text_area("설정값 (JSON)", height=160,
                                       value=json.dumps(sample["settings"], ensure_ascii=False, indent=2))
    if start:
        if choice == CUSTOM:
            try:
                settings_obj = json.loads(settings_in)
            except json.JSONDecodeError as e:
                st.error(f"설정값 JSON을 읽지 못했습니다: {e}")
                settings_obj = None
            if settings_obj is not None and body_in.strip():
                st.session_state.run = run_check("직접 입력한 대회", body_in, settings_obj, None, mode)
            elif settings_obj is not None:
                st.error("대회 본문을 넣어 주세요.")
        else:
            c = CONTESTS[choice]
            st.session_state.run = run_check(c["title"], c["body"], c["settings"], c["demo_extraction"], mode)

    run = st.session_state.get("run")
    if run is not None:
        run.setdefault("id", uuid.uuid4().hex[:8])  # 이 수정 전에 만든 점검 결과에도 id를 붙인다
    if not run:
        with st.container(border=True, key="panel-empty"):
            st.markdown(
                heading("왼쪽에서 대회를 고르고 '점검 시작'을 누르세요.")
                + '<div class="rs-steps">'
                  '<div class="rs-step"><b>① 평가 구조 추출</b><span>AI가 대회 본문에서 단계, 평가 방법, 비율을 뽑고 근거 문장을 함께 적습니다.</span></div>'
                  '<div class="rs-step"><b>② 설정·화면과 대조</b><span>뽑은 구조를 운영 설정값과 참가자 화면 표시와 맞춰 보고, 어긋난 곳을 경고 카드로 만듭니다.</span></div>'
                  '<div class="rs-step"><b>③ 사람이 판정</b><span>카드마다 수정·무시·공지 중 하나를 고릅니다. 높음 카드를 모두 처리해야 공개할 수 있습니다.</span></div>'
                  '</div>',
                unsafe_allow_html=True)
    else:
        cards = run["cards"]
        decisions = run["decisions"]
        high_left = [c for c in cards if c.severity == "높음" and c.id not in decisions]

        st.subheader(f"{run['title']} :blue-badge[{run['source']}]", anchor=False)
        if run["warn"]:
            st.warning(run["warn"])
        if run["missing"]:
            st.warning("AI가 적은 근거 문장 중 본문에서 그대로 찾을 수 없는 문장이 있습니다. 직접 확인하세요: "
                       + " / ".join(run["missing"]))

        total = run["total_seconds"]
        with st.container(border=True, key="panel-status"):
            top_l, top_r = st.columns([4, 1], vertical_alignment="center")
            with top_l:
                if run["published"]:
                    msg, color = "공개했습니다. (시연용: 실제로는 아무 곳에도 공개되지 않습니다)", "#12B76A"
                elif high_left:
                    msg, color = f"높음 카드 {len(high_left)}건이 남아 공개할 수 없습니다.", "#D92D20"
                elif cards:
                    msg, color = "높음 카드를 모두 처리했습니다. 공개할 수 있습니다.", "#12B76A"
                else:
                    msg, color = "불일치가 없어 공개할 수 있습니다.", "#12B76A"
                n_high = sum(c.severity == "높음" for c in cards)
                stats = [("높음 경고", f"{n_high}건"), ("낮음 경고", f"{len(cards) - n_high}건"),
                         ("처리", f"{len(decisions)}/{len(cards)}"),
                         ("자동 점검 (목표 1분 이내)", f"{run['auto_seconds']}초"),
                         ("처음부터 끝까지 (참고값)", f"{total}초" if total is not None else "진행 중")]
                st.markdown(status(msg, color, stats), unsafe_allow_html=True)
            with top_r:
                if st.button("공개", disabled=bool(high_left) or run["published"], width="stretch",
                             type="primary" if not high_left and not run["published"] else "secondary"):
                    run["published"] = True
                    st.rerun()

        if not cards:
            stages = [s for s in run["extraction"].get("stages", [])]
            items = []
            for s in stages:
                kind = "평가 단계" if s.get("scored", True) else "점수를 매기지 않는 선발(평가 아님)"
                methods = ", ".join(f"{m['method']} {m['weight']}%" if m.get("weight") else m["method"]
                                    for m in s.get("methods", [])) or "-"
                items.append((s["name"], f"{kind} · {methods}", False, False))
            comb = run["extraction"].get("combined") or {}
            items.append(("단계 간 합산 비율", "있음" if comb.get("exists") else "없음", False, False))
            with st.container(border=True, key="panel-checked"):
                st.markdown(heading("점검한 항목")
                            + '<div class="rs-muted">점검을 안 한 것과 구분하려고 보여 줍니다.</div>'
                            + rows(items), unsafe_allow_html=True)
        else:
            left, main = st.columns([1, 3], gap="medium")
            with left:
                with st.container(border=True, key="panel-cards"):
                    st.markdown(heading("경고 카드"), unsafe_allow_html=True)
                    st.progress(len(decisions) / len(cards), text=f"처리 {len(decisions)}/{len(cards)}")
                    for c in cards:
                        done = decisions.get(c.id)
                        mark = f" · ✓ {done['action']}" if done else ""
                        label = f"{c.type}  {TYPE_NAMES[c.type]} · {c.severity}{mark}"
                        tone = "ok" if done else ("hi" if c.severity == "높음" else "lo")
                        if st.button(label, key=f"pick-{tone}-{run['id']}-{c.id}", width="stretch",
                                     type="primary" if run["selected"] == c.id else "secondary"):
                            run["selected"] = c.id
                            st.rerun()
            if run["selected"] is None:
                run["selected"] = cards[0].id
            card = next(c for c in cards if c.id == run["selected"])
            # 판정 시간: 카드를 처음 연 순간부터 저장할 때까지 (판정 시간 목표 측정용)
            run["opened"].setdefault(card.id, time.time())

            with main, st.container(border=True, key="panel-detail"):
                st.markdown(
                    '<div class="rs-card-head">'
                    f'<span class="rs-letter">{esc(card.type)}</span>'
                    f'<span class="rs-card-title">{esc(TYPE_NAMES[card.type])}</span>'
                    + pill(f"심각도 {card.severity}", SEVERITY_CLASS.get(card.severity, "rs-low"))
                    + f'<span class="rs-tag">{esc(card.stage_name)}</span></div>'
                    f'<div class="rs-muted" style="margin-top:.5rem">심각도 근거: {esc(card.reason)}</div>',
                    unsafe_allow_html=True)
                c1, c2, c3 = st.columns(3, gap="small")
                with c1, st.container(border=True, key="box-evidence"):
                    st.markdown(heading("① 본문 근거", ai_badge(run["source"]))
                                + f"<mark>{esc(card.evidence)}</mark>", unsafe_allow_html=True)
                    if st.toggle("앞뒤 문장 펼치기", key=f"ctx-{run['id']}-{card.id}"):
                        for sent, hit in context(run["body"], card.evidence):
                            text = html.escape(sent)
                            st.markdown(f"<mark>{text}</mark>" if hit else text, unsafe_allow_html=True)
                with c2, st.container(border=True, key="box-settings"):
                    st.markdown(heading("② 설정값")
                                + rows((item, value, False, missing) for item, value, missing in card.settings_rows),
                                unsafe_allow_html=True)
                with c3, st.container(border=True, key="box-preview"):
                    st.markdown(heading("③ 참가자 화면 미리보기")
                                + rows((name, text, name == card.stage_name, False)
                                       for name, text in preview_rows(run["settings"])),
                                unsafe_allow_html=True)
                    if card.type == "C":
                        st.caption("최종 합산 비율은 화면에 표시되지 않습니다.")
                    if card.type == "D" and card.id not in decisions:
                        st.caption(f"'{card.stage_name}' 단계가 화면에 없습니다.")

                done = decisions.get(card.id)
                if done:
                    st.success(f"처리됨: {done['action']} ({done['seconds']}초)" + (f" · {done['note']}" if done["note"] else ""))
                    if st.button("다시 판정", key=f"redo-{run['id']}-{card.id}"):
                        decisions.pop(card.id)
                        run["opened"][card.id] = time.time()
                        run["published"] = False
                        st.rerun()
                else:
                    default = 0 if card.fixable else 2
                    action = st.radio("처리 방법", ["수정", "무시", "공지"], index=default, horizontal=True,
                                      key=f"act-{run['id']}-{card.id}")

                    def save(action_name: str, note: str = "") -> None:
                        decisions[card.id] = {
                            "action": action_name, "note": note,
                            "seconds": round(time.time() - run["opened"][card.id], 1),
                            "at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
                            "card": card.id, "type": card.type, "severity": card.severity,
                        }
                        # 다음 미처리 카드로 넘어간다
                        rest = [c.id for c in cards if c.id not in decisions]
                        if not rest:
                            finish_check(run)
                        run["selected"] = rest[0] if rest else card.id
                        st.rerun()

                    if action == "수정":
                        if card.fixable:
                            st.info(card.fix_hint)
                            st.json(card.fix_stage)
                            if st.button("설정에 반영", key=f"fix-{run['id']}-{card.id}", type="primary"):
                                run["settings"]["stages"].append(card.fix_stage)
                                save("수정", "설정에 단계 추가")
                        else:
                            st.info(card.fix_hint)
                    elif action == "무시":
                        reason = st.text_input("무시하는 사유 (필수)", key=f"why-{run['id']}-{card.id}")
                        if st.button("저장", key=f"ign-{run['id']}-{card.id}", disabled=not reason.strip()):
                            save("무시", reason.strip())
                    else:
                        # 초안은 카드마다 한 번만 만든다(화면이 다시 그려질 때마다 AI를 부르지 않게).
                        notices = run.setdefault("notices", {})
                        if card.id not in notices:
                            with st.spinner("공지 초안을 쓰는 중"):
                                notices[card.id] = make_draft(card, run["source"] == "AI 추출", API_KEY, MODEL)
                        draft_text, draft_source = notices[card.id]
                        st.markdown(f"**공지 초안** :blue-badge[{draft_source.split(' (')[0]}]")
                        if "(" in draft_source:
                            st.caption(draft_source)
                        # 초안 옆에 근거 원문을 나란히 두어 운영진이 대조한 뒤 등록하게 한다.
                        d1, d2 = st.columns([3, 2], gap="small")
                        with d1:
                            text = st.text_area("고쳐서 쓰세요", value=draft_text, key=f"notice-{run['id']}-{card.id}", height=160)
                        with d2, st.container(border=True, key="box-source"):
                            st.markdown(heading("근거 원문") + f"<mark>{esc(card.evidence)}</mark>",
                                        unsafe_allow_html=True)
                            st.caption("원문과 대조한 뒤 등록하세요. 등록 전에는 참가자에게 나가지 않습니다.")
                        if st.button("공지 등록 (시연용)", key=f"post-{run['id']}-{card.id}", type="primary"):
                            save("공지", text)

            if decisions:
                with st.expander("판정 기록 (판정 시간 측정용)"):
                    secs = [d["seconds"] for d in decisions.values()]
                    st.markdown(f"판정 {len(secs)}건 · 중앙값 {statistics.median(secs):.1f}초 (목표 30초 이내)")
                    rows_ = [{"대회": run["title"], **d} for d in decisions.values()]
                    st.dataframe(rows_, width="stretch", hide_index=True)
                    buf = io.StringIO()
                    writer = csv.DictWriter(buf, fieldnames=list(rows_[0]))
                    writer.writeheader()
                    writer.writerows(rows_)
                    st.download_button("기록 내려받기 (CSV)", buf.getvalue().encode("utf-8-sig"),
                                       file_name="precheck_decisions.csv", mime="text/csv")

    log = st.session_state.get("check_log")
    if log:
        with st.expander(f"점검 1회 시간 기록 ({len(log)}회, 자동 점검 1분 이내 목표 확인용)"):
            autos = [r["자동 점검(초)"] for r in log]
            totals = [r["처음부터 끝까지(초)"] for r in log if r["처음부터 끝까지(초)"] is not None]
            st.markdown(f"자동 점검 중앙값 {statistics.median(autos):.1f}초 · 1분 이내 {sum(t <= 60 for t in autos)}/{len(autos)}회"
                        + (f" · 처음부터 끝까지 중앙값 {statistics.median(totals):.1f}초 (참고값)" if totals else ""))
            st.dataframe(log, width="stretch", hide_index=True)
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(log[0]))
            writer.writeheader()
            writer.writerows(log)
            st.download_button("점검 시간 기록 내려받기 (CSV)", buf.getvalue().encode("utf-8-sig"),
                               file_name="precheck_check_times.csv", mime="text/csv")

# ---------------------------------------------------------------- 탭 2: 정답표 비교
def rows_to_csv(rows) -> bytes:
    rows = list(rows.to_dict("records")) if hasattr(rows, "to_dict") else list(rows)
    if not rows:
        return b""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def load_gt():
    """25개 대회 정답 목록: Secrets → 로컬 파일 순. 없으면 None (저장소에는 올리지 않는다)."""
    raw = secret("GROUND_TRUTH_25_JSON")
    if raw:
        try:
            return parse_ground_truth(json.loads(raw)), "Secrets"
        except (ValueError, KeyError) as e:
            st.sidebar.warning(f"Secrets의 정답 목록을 읽지 못했습니다: {e}")
    gt = load_ground_truth()
    return (gt, "로컬 파일") if gt else (None, "")


GT, GT_FROM = load_gt()
GT_SCORED = "25개 대회 정답 목록 (기획서 기준)" if GT else "결과 파일 채점 (예시: 가상 대회 5개 정답표)"
GT_VIRTUAL = "가상 대회 5개 (보조 확인)"

with tab_eval:
    basis = st.radio("채점 기준", [GT_SCORED, GT_VIRTUAL], horizontal=True, key="eval-basis")

    if basis == GT_SCORED:
        if GT:
            gt = GT
            n_pos = sum(len(v - gt["exclude"].get(k, set())) for k, v in gt["positives"].items())
            st.markdown(f"2026-12-09에 고정한 {len(gt['contests'])}개 대회 정답 목록(본문 설명과 설정값 불일치 {n_pos}건)으로 채점합니다. "
                        f"정답 목록은 {GT_FROM}에서 읽었습니다. "
                        "대회 본문은 저장소에 없으므로, 점검 결과 파일(JSON)을 올리면 대회 × 유형 칸 단위로 채점합니다.")
            st.caption("목표: 재현율 95% 이상 = 20건 중 19건 이상 검출. 정밀도 90% 이상 = 19건을 맞혔다면 오탐 2건 이하(19/21=90.5%, 19/22=86.4%). "
                       + (f"제외 칸 {sum(len(t) for t in gt['exclude'].values())}개 ({gt['exclude_reason']})" if gt["exclude"] else ""))
        else:
            gt = from_answer_key(ANSWER_KEY)
            st.info("25개 대회 정답 목록이 없어 가상 대회 5개 정답표(불일치 11칸)로 같은 채점 화면을 보여 줍니다. "
                    "실제 목록은 외부 판정이 끝난 뒤 Secrets(GROUND_TRUTH_25_JSON)나 로컬 파일 data/ground_truth_25.json으로 넣습니다.")
            st.download_button("예시 결과 파일 내려받기 (가상 대회 데모 추출)",
                               json.dumps({cid: {"extraction": c["demo_extraction"], "settings": c["settings"]}
                                           for cid, c in CONTESTS.items()}, ensure_ascii=False, indent=2).encode("utf-8"),
                               file_name="precheck_results_example.json", mime="application/json")
        with st.expander("결과 파일 형식"):
            st.markdown("대회 id를 키로 하는 JSON 객체입니다. 값은 셋 중 하나입니다.\n"
                        "- `[\"A\", \"D\"]`: 띄운 경고 유형 목록\n"
                        "- `{\"warnings\": [\"A\", \"D\"]}`: 같은 뜻\n"
                        "- `{\"extraction\": {...}, \"settings\": {...}}`: AI 추출 결과와 설정값. 프로토타입 규칙으로 경고를 만듭니다. "
                        "설정값이 없으면 그 대회는 채점에서 빠집니다.\n\n"
                        "파일에 없는 대회는 '경고 없음'으로 치지 않고 채점에서 뺍니다.")
            st.download_button(f"빈 틀 내려받기 ({len(gt['contests'])}개 대회)",
                               json.dumps(gt_template(gt), ensure_ascii=False, indent=2).encode("utf-8"),
                               file_name="precheck_results_template.json", mime="application/json")
        up = st.file_uploader("점검 결과 파일 (JSON)", type=["json"], key="gt-upload")
        if up is not None:
            try:
                parsed = parse_results(json.loads(up.getvalue().decode("utf-8-sig")), gt)
            except (ValueError, UnicodeDecodeError) as e:
                st.error(f"파일을 읽지 못했습니다: {e}")
                parsed = None
            if parsed:
                for e in parsed["errors"]:
                    st.warning(e)
                if parsed["unknown"]:
                    st.caption("정답 목록에 없는 대회는 무시했습니다: " + ", ".join(parsed["unknown"]))
                if parsed["missing"]:
                    st.caption(f"결과가 없어 채점에서 뺀 대회 {len(parsed['missing'])}개: " + ", ".join(parsed["missing"]))
                g = score_gt(parsed["warned"], gt)
                fmt = lambda v: "-" if v is None else f"{v:.0%}"
                m1, m2, m3 = st.columns(3)
                m1.metric("재현율", fmt(g["recall"]), f"{g['tp']}/{g['positives']}건 (목표 95%)", delta_color="off")
                m2.metric("정밀도", fmt(g["precision"]), f"{g['tp']}/{g['tp'] + g['fp']}건 (목표 90%)", delta_color="off")
                m3.metric("채점한 대회", f"{g['scored_contests']}/{len(gt['contests'])}")
                st.markdown(f"재현율 목표 {'달성' if g['recall_target_met'] else '미달'}, "
                            f"정밀도 목표 {'달성' if g['precision_target_met'] else '미달'}")
                st.caption("오탐 줄에는 원인(정의 문제, 단계 연결 실패, 기타)을 골라 두고 표를 내려받으세요.")
                if not g["rows"]:
                    st.info("경고도 정답도 없는 칸만 있어 표에 보일 줄이 없습니다.")
                else:
                    edited = st.data_editor(
                        g["rows"], hide_index=True, width="stretch", key="gt-rows",
                        disabled=["대회", "유형", "정답", "점검 결과", "판정"],
                        column_config={"오탐 원인": st.column_config.SelectboxColumn(
                            "오탐 원인", options=["", "정의 문제", "단계 연결 실패", "기타"])},
                    )
                    st.download_button("채점표 내려받기 (CSV)", rows_to_csv(edited),
                                       file_name="precheck_ground_truth_score.csv", mime="text/csv")

    else:
        st.markdown("가상 대회 5개를 모두 점검해 정답표와 대회 × 유형 20칸 단위로 비교합니다.")
        if mode == DEMO:
            st.caption("데모 모드는 정답대로 적은 예시 결과를 쓰므로 100%가 나오는 게 정상입니다. "
                       "이 결과는 대조 규칙이 맞는지만 보여 줍니다. AI 정확도는 AI 추출 모드로 재세요.")
        if st.button("5개 대회 점검하고 비교", key="eval-run"):
            results, extractions, failed = {}, {}, []
            bar = st.progress(0.0)
            for i, (cid, c) in enumerate(CONTESTS.items()):
                if mode == AI:
                    try:
                        ex = extract_with_gemini(c["body"], c["settings"], API_KEY, MODEL)
                    except ExtractionError as e:
                        failed.append(f"{cid}: {e}")
                        bar.progress((i + 1) / len(CONTESTS))
                        continue
                else:
                    ex = c["demo_extraction"]
                extractions[cid] = ex
                results[cid] = check(ex, c["settings"])
                bar.progress((i + 1) / len(CONTESTS))
            st.session_state.eval = {"mode": mode, "results": results, "extractions": extractions, "failed": failed}

        ev = st.session_state.get("eval")
        if ev:
            r = compare(ev["results"], ANSWER_KEY)
            if ev["failed"]:
                st.warning("자동 추출에 실패한 대회는 비교에서 빠졌습니다: " + " / ".join(ev["failed"]))
            m1, m2, m3, m4 = st.columns(4)
            fmt = lambda v: "-" if v is None else f"{v:.0%}"
            m1.metric("재현율 (정답 불일치 중 잡은 비율)", fmt(r["recall"]), f"{r['tp']}/{r['tp'] + r['fn']}건", delta_color="off")
            m2.metric("정밀도 (띄운 경고 중 정답 비율)", fmt(r["precision"]), f"{r['tp']}/{r['tp'] + r['fp']}건", delta_color="off")
            m3.metric("심각도 일치", f"{r['severity_match']}/{r['severity_total']}")
            m4.metric("함정 칸 오탐", f"{r['trap_fp']}/{r['traps']}")
            st.caption("이 표는 코드를 고칠 때마다 결과가 정답표와 어긋나지 않는지 보는 보조 확인이다. "
                       "기획서의 재현율 95%·정밀도 90% 목표는 25개 대회 정답 목록(불일치 20건)으로 잰다. "
                       "가상 대회 20칸은 작은 표본이라 방향만 보여 준다.")
            st.caption(f"실행 방식: {ev['mode']}")
            st.dataframe(r["rows"], width="stretch", hide_index=True)
            st.download_button("추출 결과 내려받기 (JSON)",
                               json.dumps(ev["extractions"], ensure_ascii=False, indent=2).encode("utf-8"),
                               file_name="precheck_extractions.json", mime="application/json",
                               help="AI 추출 결과를 저장해 두면 나중에 데모 모드의 예시 결과로 바꿔 넣을 수 있습니다.")

# ---------------------------------------------------------------- 탭 3: 가상 대회 보기
with tab_data:
    pick = st.selectbox("대회", list(CONTESTS), format_func=lambda k: f"{k} {CONTESTS[k]['title']}", key="view")
    c = CONTESTS[pick]
    st.caption(c["note"])
    a, b = st.columns([3, 2], gap="medium")
    with a, st.container(border=True, key="panel-body"):
        st.markdown(heading("대회 본문"), unsafe_allow_html=True)
        st.text(c["body"])
    with b:
        with st.container(border=True, key="panel-view-preview"):
            st.markdown(heading("참가자 화면 미리보기")
                        + rows((name, text, False, False) for name, text in preview_rows(c["settings"])),
                        unsafe_allow_html=True)
        with st.container(border=True, key="panel-view-settings"):
            st.markdown(heading("설정값"), unsafe_allow_html=True)
            st.json(c["settings"], expanded=1)
    if st.toggle("정답 보기 (판정자에게는 보여 주지 마세요)", key="show-answer"):
        st.dataframe([{"유형": f"{t} {TYPE_NAMES[t]}", "불일치": "있음" if ANSWER_KEY[(pick, t)]["mismatch"] else "없음",
                       "심각도": ANSWER_KEY[(pick, t)]["severity"], "근거·이유": ANSWER_KEY[(pick, t)]["reason"]}
                      for t in "ABCD"], width="stretch", hide_index=True)
