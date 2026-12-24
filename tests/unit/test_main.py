from fastapi import FastAPI

from app.core.config import get_settings
from app.main import create_app


def test_create_app() -> None:
    application = create_app()

    assert isinstance(application, FastAPI)
    assert application.title == "JC IPAM API"
    assert application.version == "0.1.0"


def test_create_app_custom_settings(monkeypatch) -> None:
    monkeypatch.setenv("APP_NAME", "IPAM Test API")
    monkeypatch.setenv("APP_VERSION", "9.9.9")

    get_settings.cache_clear()

    try:
        application = create_app()

        assert application.title == "IPAM Test API"
        assert application.version == "9.9.9"
    finally:
        get_settings.cache_clear()
