from pathlib import Path

from creator_assistant.db.models import Creator
from creator_assistant.db.session import session_scope


def test_session_scope_creates_tables_and_commits(tmp_path: Path) -> None:
    database_path = tmp_path / "creator-assistant.db"
    database_url = f"sqlite+pysqlite:///{database_path}"

    with session_scope(database_url) as session:
        session.add(
            Creator(
                platform="douyin",
                creator_id="creator-1",
                nickname="Street Food Lab",
                profile_url="https://example.com/creator-1",
                bio=None,
            )
        )

    with session_scope(database_url) as session:
        assert session.query(Creator).count() == 1
