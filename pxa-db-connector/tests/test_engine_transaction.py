"""커넥션풀 / 트랜잭션(commit·rollback) 테스트."""
import pytest
from pxa_db_connector import DbError
from sqlalchemy import text

from pxa_db_connector import (
    dispose_engine,
    get_engine,
    session_scope,
)

from tests.conftest import Member


def test_engine_required_before_use():
    dispose_engine()
    with pytest.raises(DbError):
        get_engine()
    with pytest.raises(DbError):
        with session_scope():
            pass


def test_commit_on_success(db_engine):
    with session_scope() as db:
        db.add(Member(username="a", email="a@x.com"))
    with session_scope() as db:
        assert db.execute(text("SELECT COUNT(*) FROM members")).scalar_one() == 1


def test_rollback_on_exception(db_engine):
    with pytest.raises(RuntimeError):
        with session_scope() as db:
            db.add(Member(username="b", email="b@x.com"))
            db.flush()
            raise RuntimeError("의도적 실패")
    # 예외 발생 시 rollback 되어 저장되지 않아야 한다
    with session_scope() as db:
        assert db.execute(text("SELECT COUNT(*) FROM members")).scalar_one() == 0


def test_sqlite_engine_has_no_pool_options(db_engine):
    # sqlite 는 QueuePool 옵션 없이 생성된다(에러 없이 동작)
    assert db_engine.dialect.name == "sqlite"
