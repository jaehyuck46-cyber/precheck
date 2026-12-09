"""scripts/keepalive.py — 배포된 Streamlit 앱을 열어 깨어 있는지 확인하고, 잠들어 있으면 깨운다.

GitHub Actions(keepalive.yml)가 실행한다. 결과는 한 줄로 로그에 남긴다.
    2026-12-10 09:17:03 KST | 깨어 있었음 | 12초 | https://....streamlit.app

결과 종류
    깨어 있었음 : 열자마자 앱 제목이 보였다
    깨웠음      : 잠들기 화면의 깨우기 버튼을 눌렀고, 제목이 다시 보였다
    잠들어 있었음(깨우지 않음) : WAKE=false(측정 모드)라서 버튼을 누르지 않았다
    실패        : 제목도 버튼도 못 찾았거나, 깨운 뒤에도 제목이 안 보였다 → 작업을 실패로 끝낸다

환경 변수
    APP_URL : 배포된 앱 주소 (GitHub 저장소 Secrets에서 받는다)
    WAKE    : "true"면 잠들어 있을 때 깨우고, "false"면 상태만 기록한다 (기본 true)
"""

import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

APP_URL = os.environ.get("APP_URL", "").strip()
if not APP_URL:
    # Secret 등록을 잊었을 때 KeyError 대신 무엇을 해야 하는지 알려 주고 끝낸다.
    sys.exit("APP_URL이 없습니다. GitHub 저장소 Settings → Secrets and variables → Actions의 "
             "Secrets에 배포된 앱 주소를 APP_URL로 등록해 주세요.")
WAKE = os.environ.get("WAKE", "true").strip().lower() == "true"

# app.py의 APP_TITLE과 같아야 한다.
APP_TITLE = "프리체크(가칭)"

# 잠들기 화면의 깨우기 버튼 문구로 가정한 값. 실제 잠든 화면에서는 아직 확인하지 않았다. [확인 필요]
# 결과가 "실패"로 나오면 keepalive-screenshot 아티팩트에서 실제 문구를 보고 고친다.
WAKE_BUTTON_TEXT = "Yes, get this app back up!"

FIRST_LOOK_SECONDS = 60    # 페이지를 연 뒤 제목이나 버튼이 나타나길 기다리는 시간
WAKE_UP_SECONDS = 300      # 버튼을 누른 뒤 앱이 다시 뜨길 기다리는 시간. 실제로 몇 초 걸리는지는 [확인 필요]

KST = ZoneInfo("Asia/Seoul")


def text_visible(page, text: str) -> bool:
    """페이지와 그 안의 모든 iframe에서 text가 보이면 True.
    2026-12-09 확인: *.streamlit.app 바깥 페이지에는 플랫폼 화면만 있고, 앱 본문은 .../~/+/ iframe 안에 뜬다.
    잠든 화면의 구조는 아직 [확인 필요]이고 구조가 바뀔 수도 있어서, 모든 프레임을 다 찾아본다."""
    for frame in page.frames:
        try:
            if frame.get_by_text(text, exact=False).first.is_visible():
                return True
        except Exception:
            continue
    return False


def find_wake_button(page):
    """모든 프레임에서 깨우기 버튼을 찾는다. 없으면 None."""
    for frame in page.frames:
        try:
            button = frame.get_by_role("button", name=WAKE_BUTTON_TEXT)
            if button.count() > 0 and button.first.is_visible():
                return button.first
        except Exception:
            continue
    return None


def wait_until(page, condition, seconds: int) -> bool:
    """condition()이 참이 될 때까지 2초 간격으로 최대 seconds초 기다린다."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if condition():
            return True
        page.wait_for_timeout(2000)
    return False


def check_app() -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(APP_URL, wait_until="domcontentloaded", timeout=120_000)

            # 1) 앱 제목이나 깨우기 버튼 중 하나가 보일 때까지 기다린다.
            wait_until(page, lambda: text_visible(page, APP_TITLE) or find_wake_button(page) is not None,
                       FIRST_LOOK_SECONDS)

            # 2) 제목이 보이면 원래 깨어 있었던 것이다.
            if text_visible(page, APP_TITLE):
                return "깨어 있었음"

            # 3) 버튼이 보이면 잠들어 있던 것이다.
            button = find_wake_button(page)
            if button is None:
                return "실패(제목도 깨우기 버튼도 찾지 못함)"
            if not WAKE:
                return "잠들어 있었음(깨우지 않음)"

            button.click()
            if wait_until(page, lambda: text_visible(page, APP_TITLE), WAKE_UP_SECONDS):
                return "깨웠음"
            return "실패(깨우기 버튼을 눌렀지만 제목이 보이지 않음)"
        finally:
            # 마지막 화면을 남겨 두면, 버튼 문구가 바뀌었을 때 원인을 바로 볼 수 있다.
            try:
                page.screenshot(path="keepalive-screenshot.png", full_page=True)
            except Exception:
                pass
            browser.close()


def main() -> int:
    started = datetime.now(KST)
    t0 = time.time()
    try:
        result = check_app()
    except Exception as e:  # 주소 오류, 시간 초과 등
        result = f"실패({type(e).__name__}: {e})"
    elapsed = round(time.time() - t0)

    line = f"{started:%Y-%m-%d %H:%M:%S} KST | {result} | {elapsed}초 | 깨우기={'켬' if WAKE else '끔'}"
    print(line)

    # GitHub Actions 실행 화면의 요약(Summary)에도 같은 줄을 남긴다.
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    return 1 if result.startswith("실패") else 0


if __name__ == "__main__":
    sys.exit(main())
