"""앱 화면: 새 점검을 하면 공지 초안 칸이 이전 점검의 문장을 남기지 않는다."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

import precheck_core.extract as extract
import precheck_core.notice as notice
from precheck_core.data import load_contests

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _fake_extract(body, settings, key, model):
    for c in load_contests().values():
        if c["body"] == body:
            return c["demo_extraction"]
    raise extract.ExtractionError("no")


def _start(at, mode_index):
    mode = [r for r in at.radio if r.label == "실행 방식"][0]
    mode.set_value(mode.options[mode_index]).run()
    [b for b in at.button if b.label == "점검 시작"][0].click().run()
    act = [r for r in at.radio if r.label == "처리 방법"][0]
    if act.value != "공지":
        act.set_value("공지").run()


def test_new_check_replaces_old_notice_text(monkeypatch):
    monkeypatch.setattr(extract, "extract_with_gemini", _fake_extract)
    monkeypatch.setattr(notice, "draft_with_gemini",
                        lambda card, key, model: f'[평가 방식 안내] 화면과 달리 AI 평가가 들어갑니다. "{card.evidence}"')
    at = AppTest.from_file(APP, default_timeout=60)
    at.secrets["GEMINI_API_KEY"] = "fake"
    at.run()

    _start(at, 0)  # 데모 모드: 유형별 틀
    assert any("유형별 틀" in m.value for m in at.markdown if "공지 초안" in m.value)
    demo_text = at.text_area[0].value

    _start(at, 1)  # AI 모드로 새 점검: 칸도 AI 초안으로 바뀌어야 한다
    assert any("AI 초안" in m.value for m in at.markdown if "공지 초안" in m.value)
    assert at.text_area[0].value != demo_text
    assert at.text_area[0].value.startswith("[평가 방식 안내] 화면과 달리")
    assert not at.exception
