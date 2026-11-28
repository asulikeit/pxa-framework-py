"""SQL 파사드(query/query_one/execute) 테스트.

세션·트랜잭션을 직접 다루지 않고 SQL 파일명만으로 실행되는지 검증한다.
"""
import pytest
from sqlalchemy import text

from pxa_db_connector import (
    SqlRepository,
    clear_sql_dirs,
    execute,
    query,
    query_one,
    register_sql_dirs,
    session_scope,
)


@pytest.fixture()
def app_sql(db_engine, tmp_path):
    """앱 SQL 디렉토리를 등록하고 users 테이블을 준비한다."""
    (tmp_path / "find_users.sql").write_text(
        "SELECT id, username FROM users ORDER BY id", encoding="utf-8"
    )
    (tmp_path / "insert_user.sql").write_text(
        "INSERT INTO users (id, username, email) "
        "VALUES (:id, :username, :email)",
        encoding="utf-8",
    )
    (tmp_path / "delete_user.sql").write_text(
        "DELETE FROM users WHERE id = :id", encoding="utf-8"
    )
    (tmp_path / "echo_name.sql").write_text(
        "SELECT :name AS value", encoding="utf-8"
    )
    with db_engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE users (id INTEGER, username TEXT, email TEXT)")
        )
    clear_sql_dirs()
    register_sql_dirs(tmp_path)
    yield tmp_path
    clear_sql_dirs()


def _add(user_id: int, username: str) -> int:
    return execute(
        "insert_user", id=user_id, username=username,
        email=f"{username}@x.com",
    )


def test_execute_inserts_and_commits(app_sql):
    # 세션/트랜잭션을 직접 열지 않아도 커밋된다
    assert _add(1, "alice") == 1
    assert query("find_users") == [{"id": 1, "username": "alice"}]


def test_query_one_returns_first_row_or_none(app_sql):
    assert query_one("find_users") is None
    _add(1, "alice")
    assert query_one("find_users")["username"] == "alice"


def test_execute_returns_affected_rows(app_sql):
    _add(1, "alice")
    _add(2, "bob")
    assert execute("delete_user", id=1) == 1
    assert execute("delete_user", id=99) == 0


def test_bind_parameter_named_name_is_allowed(app_sql):
    # name 은 positional-only 라 :name 바인드 파라미터와 충돌하지 않는다
    assert query_one("echo_name", name="alice")["value"] == "alice"


def test_failure_rolls_back_and_raises(app_sql):
    with pytest.raises(Exception):
        execute("insert_user", id=1)        # 바인드 파라미터 누락 -> 실패
    # 실패한 트랜잭션은 롤백되어 아무것도 남지 않는다
    assert query("find_users") == []


def test_bundled_sql_still_reachable(app_sql):
    # 앱 디렉토리를 등록해도 패키지 동봉 SQL 은 계속 찾을 수 있다
    _add(1, "kimchi")
    rows = query("example_user_search", keyword="kim", limit=10, offset=0)
    assert len(rows) == 1
    assert rows[0]["username"] == "kimchi"


def test_app_sql_overrides_bundled(db_engine, tmp_path):
    # 같은 이름이면 앱 SQL 이 패키지 동봉 SQL 을 덮어쓴다
    (tmp_path / "example_user_search.sql").write_text(
        "SELECT 42 AS answer", encoding="utf-8"
    )
    clear_sql_dirs()
    register_sql_dirs(tmp_path)
    try:
        assert query_one("example_user_search")["answer"] == 42
    finally:
        clear_sql_dirs()


def test_missing_sql_reports_search_paths(db_engine):
    clear_sql_dirs()
    with pytest.raises(FileNotFoundError) as exc:
        query("no_such_sql")
    assert "no_such_sql.sql" in str(exc.value)


def test_multiple_statements_share_one_transaction(app_sql):
    # 여러 SQL 을 하나의 트랜잭션으로 묶으려면 session_scope 를 쓴다
    with pytest.raises(RuntimeError):
        with session_scope() as db:
            sql = SqlRepository(db)
            sql.execute("insert_user", id=1, username="a", email="a@x.com")
            sql.execute("insert_user", id=2, username="b", email="b@x.com")
            raise RuntimeError("중간 실패")
    assert query("find_users") == []       # 둘 다 롤백
