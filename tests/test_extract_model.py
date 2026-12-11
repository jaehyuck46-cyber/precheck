"""Gemini 모델 기본값과 생성 옵션."""

from precheck_core.extract import DEFAULT_MODEL, generation_options


def test_default_model_is_not_25():
    # 2.5 모델은 새 사용자에게 404가 난다(2026-12-11 배포 앱)
    assert not DEFAULT_MODEL.startswith("gemini-2")


def test_gemini3_keeps_default_temperature():
    for m in ["gemini-3.5-flash-lite", "gemini-3.8-flash", "models/gemini-3.6-flash"]:
        opts = generation_options(m)
        assert opts["response_mime_type"] == "application/json"
        assert "temperature" not in opts


def test_gemini2_uses_zero_temperature():
    assert generation_options("gemini-2.5-flash")["temperature"] == 0
    assert generation_options("models/gemini-2.0-flash")["temperature"] == 0


def test_unknown_name_has_no_temperature():
    assert "temperature" not in generation_options("some-other-model")
