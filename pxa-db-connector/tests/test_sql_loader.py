"""SQL 파일 분리 실행(ORM/SQL 혼용) 테스트."""
import pytest
from sqlalchemy import text

from pxa_db_connector import SqlRepository, session_scope


def _seed(db_engine):
    with db_engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE users (id INTEGER, username TEXT, email TEXT)")
        )
        conn.execute(
            text("INSERT INTO users VALUES (1,'kimchi','k@x.com'),"
                 "(2,'parker','p@x.com')")
        )


def test_query_from_bundled_sql_file(db_engine):
    _seed(db_engine)
    with session_scope() as db:
        rows = SqlRepository(db).query(
            "example_user_search", keyword="kim", limit=10, offset=0
        )
    assert len(rows) == 1
    assert rows[0]["username"] == "kimchi"


def test_query_one_and_null_keyword(db_engine):
    _seed(db_engine)
    with session_scope() as db:
        rows = SqlRepository(db).query(
            "example_user_search", keyword=None, limit=10, offset=0
        )
        assert len(rows) == 2
        one = SqlRepository(db).query_one(
            "example_user_search", keyword=None, limit=1, offset=0
        )
        assert one["id"] == 2


def test_app_can_add_own_sql_dir(db_engine, tmp_path):
    (tmp_path / "count_users.sql").write_text(
        "SELECT COUNT(*) AS cnt FROM users", encoding="utf-8"
    )
    _seed(db_engine)
    with session_scope() as db:
        repo = SqlRepository(db, sql_dirs=[tmp_path])
        assert repo.query_one("count_users")["cnt"] == 2


def test_missing_sql_file_raises(db_engine):
    with session_scope() as db:
        with pytest.raises(FileNotFoundError):
            SqlRepository(db).query("no_such_sql")
