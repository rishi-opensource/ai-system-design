import pytest
from pydantic import ValidationError

from app.config import Settings
from app.providers.llm import get_llm


def test_defaults(settings):
    assert settings.app_name == "DocuMind"
    assert settings.llm_model == "gemini-2.5-flash"
    assert settings.temperature == 0.0


def test_environment_variables_override_defaults(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-pro")
    monkeypatch.setenv("TEMPERATURE", "0.5")
    settings = Settings(_env_file=None)
    assert settings.llm_model == "gemini-2.5-pro"
    assert settings.temperature == 0.5


def test_bad_values_fail_early(monkeypatch):
    monkeypatch.setenv("TEMPERATURE", "very hot")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_api_key_is_hidden_when_printed(settings):
    assert "test-not-a-real-key" not in str(settings)
    assert "test-not-a-real-key" not in repr(settings.google_api_key)


def test_get_llm_uses_settings(settings):
    llm = get_llm(settings)  # builds the client only; no API call is made
    assert llm.model == settings.llm_model
    assert llm.temperature == settings.temperature
