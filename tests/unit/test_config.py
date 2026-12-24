from app.core.config import Settings, get_settings


def test_default_settings(monkeypatch) -> None:
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)

    settings = Settings(_env_file=None)

    assert settings.app_name == "JC IPAM API"
    assert settings.app_version == "0.1.0"
    assert settings.environment == "development"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.api_port == 8001
    assert settings.postgres_db == "jc_ipam"
    assert settings.postgres_user == "jc_ipam"
    assert settings.postgres_host == "127.0.0.1"
    assert settings.postgres_port == 5433


def test_settings_cache() -> None:
    get_settings.cache_clear()
    try:
        assert get_settings() is get_settings()
    finally:
        get_settings.cache_clear()


def test_environment_override(monkeypatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("API_PORT", "8002")

    settings = Settings(_env_file=None)

    assert settings.environment == "testing"
    assert settings.api_port == 8002


def test_database_url() -> None:
    settings = Settings(
        _env_file=None,
        postgres_db="test_ipam",
        postgres_user="test_user",
        postgres_password="test_password",
        postgres_host="localhost",
        postgres_port=5434,
    )

    url = settings.database_url

    assert url.drivername == "postgresql+psycopg"
    assert url.username == "test_user"
    assert url.password == "test_password"
    assert url.host == "localhost"
    assert url.port == 5434
    assert url.database == "test_ipam"


def test_password_is_masked() -> None:
    settings = Settings(
        _env_file=None,
        postgres_password="test_secret",
    )

    assert "test_secret" not in repr(settings)
    assert "test_secret" not in str(settings.database_url)


def test_database_password_with_special_characters() -> None:
    password = "test@password:/#"

    settings = Settings(
        _env_file=None,
        postgres_password=password,
    )

    assert settings.database_url.password == password
