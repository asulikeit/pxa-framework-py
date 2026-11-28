"""SQL 실행 파사드 — 주니어 개발자용 최상위 API.

개발자는 커넥션 풀/세션/트랜잭션을 몰라도 된다. .sql 파일명과 파라미터만
넘기면 프레임워크가 풀에서 커넥션을 꺼내 트랜잭션 안에서 실행하고
(성공 시 commit, 예외 시 rollback) 커넥션을 풀로 반환한다.

    from pxa_db_connector import query, query_one, execute, register_sql_dirs

    register_sql_dirs("sql")          # 앱 시작 시 1회
    rows = query("user_search", keyword="kim", limit=10, offset=0)
    user = query_one("find_user", user_id=7)
    n = execute("deactivate_user", user_id=7)      # 영향받은 행 수

여러 SQL 을 하나의 트랜잭션으로 묶어야 하면 session_scope 를 사용한다::

    from pxa_db_connector import session_scope, SqlRepository

    with session_scope() as db:
        sql = SqlRepository(db)
        sql.execute("withdraw", account_id=1, amount=100)
        sql.execute("deposit", account_id=2, amount=100)
"""
from __future__ import annotations

from typing import Any, Optional

from .engine import session_scope
from .sql_loader import SqlRepository


# name 은 positional-only(/) — SQL 바인드 파라미터 :name 과 충돌하지 않는다.
def query(name: str, /, **params: Any) -> list[dict]:
    """SELECT 류 SQL 을 실행하고 dict 리스트를 반환한다."""
    with session_scope() as db:
        return SqlRepository(db).query(name, **params)


def query_one(name: str, /, **params: Any) -> Optional[dict]:
    """SELECT 결과의 첫 행(dict)을 반환한다. 없으면 None."""
    with session_scope() as db:
        return SqlRepository(db).query_one(name, **params)


def execute(name: str, /, **params: Any) -> int:
    """INSERT/UPDATE/DELETE 류 SQL 을 실행하고 영향받은 행 수를 반환한다.

    성공 시 자동 commit, 예외 발생 시 자동 rollback 된다.
    """
    with session_scope() as db:
        return SqlRepository(db).execute(name, **params)
