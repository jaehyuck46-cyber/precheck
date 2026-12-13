# ui_style.py — 룰싱크 화면의 공통 모양(글꼴, 패널, 배지, 행 목록).
#
# 색과 글자 크기 같은 기본값은 .streamlit/config.toml의 [theme]에서 정한다.
# 여기에는 theme로 못 하는 것만 둔다: 흰 패널, 배지, 근거 강조, 카드 목록 버튼의 심각도 표시.
# 패널은 st.container(border=True, key="panel-…")로 만들고, key가 붙인 CSS 클래스(st-key-panel-…)로 꾸민다.

import html

CSS = """
<style>
@import url("https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css");

[data-testid="stMainBlockContainer"] { max-width: 1360px; padding-top: 2.2rem; padding-bottom: 4rem; }
h1 { letter-spacing: -0.02em; }

/* 흰 패널: 회색 바탕 위에 카드처럼 보이게 */
[class*="st-key-panel"] { background: #FFFFFF; box-shadow: 0 1px 3px rgba(16, 24, 40, 0.06); }
/* 패널 안의 작은 상자(본문 근거, 설정값, 참가자 화면) */
[class*="st-key-box"] { background: #F8FAFC; }

/* 탭 이름을 조금 크게 */
[data-baseweb="tab"] p { font-size: 1.05rem; font-weight: 600; }

/* 카드 목록 버튼: 글자 왼쪽 정렬, 심각도별 왼쪽 띠 */
[class*="st-key-pick-"] button { justify-content: flex-start; text-align: left; padding: 0.55rem 0.8rem; }
[class*="st-key-pick-"] button p { text-align: left; }
[class*="st-key-pick-hi"] button { border-left: 5px solid #D92D20; }
[class*="st-key-pick-lo"] button { border-left: 5px solid #F79009; }
[class*="st-key-pick-ok"] button { border-left: 5px solid #12B76A; }
[class*="st-key-pick-ok"] button p { color: #475467; }

mark { background: #FFF1B8; color: inherit; padding: 0.05rem 0.2rem; border-radius: 4px; }

.rs-h { display: flex; align-items: center; gap: 0.5rem; font-weight: 700; font-size: 1.05rem;
        color: #101828; margin: 0 0 0.35rem 0; }
.rs-muted { color: #5B6777; font-size: 0.92rem; }
.rs-tag { font-size: 0.78rem; font-weight: 600; padding: 0.12rem 0.55rem; border-radius: 999px;
          background: #E8EEF7; color: #1F4E8C; white-space: nowrap; }
.rs-pill { font-size: 0.85rem; font-weight: 700; padding: 0.15rem 0.65rem; border-radius: 999px; white-space: nowrap; }
.rs-high { background: #FDECEC; color: #B42318; }
.rs-low  { background: #FFF4E5; color: #B54708; }
.rs-ok   { background: #E7F6EC; color: #1E7B43; }

.rs-status { display: flex; align-items: center; gap: 0.6rem; font-weight: 700; font-size: 1.15rem; color: #101828; }
.rs-dot { width: 0.75rem; height: 0.75rem; border-radius: 50%; display: inline-block; flex: none; }
.rs-stats { display: flex; flex-wrap: wrap; gap: 2.2rem; margin-top: 0.7rem; }
.rs-stat b { display: block; font-size: 1.45rem; line-height: 1.2; color: #101828; }
.rs-stat span { color: #5B6777; font-size: 0.85rem; }

.rs-card-head { display: flex; align-items: center; gap: 0.7rem; flex-wrap: wrap; }
.rs-letter { display: inline-flex; width: 2.1rem; height: 2.1rem; border-radius: 9px; background: #1F4E8C;
             color: #FFFFFF; align-items: center; justify-content: center; font-weight: 800; font-size: 1.1rem; }
.rs-card-title { font-size: 1.4rem; font-weight: 700; color: #101828; }

.rs-rows { margin: 0; }
.rs-row { display: flex; justify-content: space-between; gap: 1rem; padding: 0.4rem 0; border-bottom: 1px solid #E4E9F0; }
.rs-row:last-child { border-bottom: none; }
.rs-row .k { color: #475467; }
.rs-row .v { font-weight: 600; text-align: right; }
.rs-row.hit .k, .rs-row.hit .v { color: #1F4E8C; font-weight: 700; }
.rs-row .miss { color: #B42318; font-weight: 700; }

.rs-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-top: 1rem; }
.rs-step { background: #F8FAFC; border: 1px solid #E4E9F0; border-radius: 10px; padding: 1rem 1.1rem; }
.rs-step b { display: block; font-size: 1.05rem; margin-bottom: 0.3rem; color: #101828; }
.rs-step span { color: #5B6777; font-size: 0.92rem; }
</style>
"""

SEVERITY_CLASS = {"높음": "rs-high", "낮음": "rs-low"}


def esc(text) -> str:
    return html.escape(str(text))


def heading(text: str, tag: str = "") -> str:
    """패널 안의 소제목. tag가 있으면 옆에 작은 배지를 붙인다."""
    badge = f'<span class="rs-tag">{esc(tag)}</span>' if tag else ""
    return f'<div class="rs-h">{esc(text)}{badge}</div>'


def pill(text: str, cls: str) -> str:
    return f'<span class="rs-pill {cls}">{esc(text)}</span>'


def rows(items) -> str:
    """(이름, 값, 강조, 빨간 값) 목록을 왼쪽 이름·오른쪽 값의 줄로 그린다."""
    out = []
    for key, value, hit, miss in items:
        v = f'<span class="miss">{esc(value)}</span>' if miss else esc(value)
        out.append(f'<div class="rs-row{" hit" if hit else ""}"><span class="k">{esc(key)}</span>'
                   f'<span class="v">{v}</span></div>')
    return '<div class="rs-rows">' + "".join(out) + "</div>"


def status(text: str, color: str, stats) -> str:
    """점검 결과 맨 위 줄: 상태 문장과 숫자 몇 개."""
    cells = "".join(f'<div class="rs-stat"><b>{esc(v)}</b><span>{esc(k)}</span></div>' for k, v in stats)
    return (f'<div class="rs-status"><span class="rs-dot" style="background:{color}"></span>{esc(text)}</div>'
            f'<div class="rs-stats">{cells}</div>')
