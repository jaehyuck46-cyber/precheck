# app.py — 프리체크(가칭) 배포 확인용 빈 앱
#
# 이 앱의 목적은 기능이 아니라 세 가지 확인이다.
#   1) Streamlit Community Cloud에 배포가 되는가
#   2) Secrets(GEMINI_API_KEY)가 앱에서 읽히는가 (값은 절대 화면에 내보내지 않는다)
#   3) 무료 앱이 언제 잠드는가 (keepalive 워크플로가 이 앱의 제목을 보고 깨어 있는지 판단한다)

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

# keepalive 스크립트가 이 문구가 화면에 보이는지로 "앱이 깨어 있다"를 판단한다.
# 바꾸면 scripts/keepalive.py의 APP_TITLE도 같이 바꿔야 한다.
APP_TITLE = "프리체크(가칭)"

st.set_page_config(page_title=APP_TITLE)
st.title(APP_TITLE)

# 현재 시각(한국 시간). 페이지를 새로 열 때마다 갱신되므로 "앱이 실제로 실행됐다"는 표시도 된다.
now = datetime.now(ZoneInfo("Asia/Seoul"))
st.write(f"현재 시각: {now:%Y-%m-%d %H:%M:%S} (KST)")


def has_gemini_key() -> bool:
    """GEMINI_API_KEY가 Secrets에 있으면 True. 키 값 자체는 어디에도 출력하지 않는다."""
    try:
        return bool(st.secrets.get("GEMINI_API_KEY"))
    except Exception:
        # 로컬에서 .streamlit/secrets.toml이 아예 없으면 st.secrets 접근 자체가 오류를 낸다.
        return False


if has_gemini_key():
    st.success("키 확인됨")
else:
    st.warning("키 없음: Streamlit Community Cloud 앱 설정의 Secrets에 GEMINI_API_KEY를 등록해 주세요.")
