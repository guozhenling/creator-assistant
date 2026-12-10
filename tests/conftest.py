"""Shared pytest fixtures.

``db_session``: an in-memory SQLite Session with all ORM tables created, for
repository/agent tests that need a real DB without touching the dev database.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from creator_assistant.db.base import Base


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def _isolated_database(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Default every test to its own SQLite file; tests may still override it."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'test.db'}")


@pytest.fixture(autouse=True)
def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests must never reach real platforms; fail fast if one tries."""
    import socket

    # Drop proxy settings so every outbound connection is direct and hits the guard.
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    real_connect = socket.socket.connect

    def guarded_connect(self, address):  # noqa: ANN001
        host = address[0] if isinstance(address, tuple) else address
        if host not in {"127.0.0.1", "::1", "localhost"} and not str(host).startswith("/"):
            raise RuntimeError(f"Network access is disabled in tests (attempted {address!r})")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
