from unittest.mock import MagicMock

from app.db import session


def test_session_factory_configuration():
    assert session.SessionLocal.kw["bind"] is session.engine
    assert session.SessionLocal.kw["autoflush"] is False
    assert session.SessionLocal.kw["expire_on_commit"] is False


def test_get_db_closes_session(monkeypatch):
    mock_session = MagicMock()
    context_manager = MagicMock()
    context_manager.__enter__.return_value = mock_session

    monkeypatch.setattr(
        session,
        "SessionLocal",
        lambda: context_manager,
    )

    dependency = session.get_db()

    assert next(dependency) is mock_session

    dependency.close()

    context_manager.__exit__.assert_called_once()
