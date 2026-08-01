from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


def test_allowed_origins_are_parsed() -> None:
    settings = Settings(
        app_env="test",
        allowed_origins="https://one.example, https://two.example",
        _env_file=None,
    )

    assert settings.cors_origins == ["https://one.example", "https://two.example"]


def test_wildcard_origin_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Wildcard origins"):
        Settings(app_env="test", allowed_origins="*", _env_file=None)


def test_non_test_startup_requires_llm_configuration() -> None:
    settings = Settings(app_env="production", _env_file=None)

    with pytest.raises(RuntimeError, match="LLM_API_KEY, LLM_BASE_URL, LLM_MODEL"):
        with TestClient(create_app(settings)):
            pass


def test_test_environment_does_not_require_llm_configuration() -> None:
    settings = Settings(app_env="test", _env_file=None)

    settings.validate_runtime()


def test_development_can_start_for_request_scoped_llm_configuration() -> None:
    settings = Settings(app_env="development", _env_file=None)

    settings.validate_runtime()


def test_llm_configuration_loads_from_env_file() -> None:
    env_file = Path(__file__).with_name(".test-settings.env")
    try:
        env_file.write_text(
            "APP_ENV=production\n"
            "LLM_API_KEY=test-key\n"
            "LLM_BASE_URL=https://llm.example/v1\n"
            "LLM_MODEL=test-model\n",
            encoding="utf-8",
        )

        settings = Settings(_env_file=env_file)

        assert settings.llm_api_key == "test-key"
        assert settings.llm_base_url == "https://llm.example/v1"
        assert settings.llm_model == "test-model"
        settings.validate_runtime()
    finally:
        env_file.unlink(missing_ok=True)
