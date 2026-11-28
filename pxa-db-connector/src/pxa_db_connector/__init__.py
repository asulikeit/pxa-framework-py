"""pxa-db-connector — DB 관련 일체.

**단독 사용 가능**: 다른 pxa 패키지에 의존하지 않는다(SQLAlchemy 만 사용).
설정 관리는 개발자의 몫이며, 이 패키지는 ``DbSettings`` 만 받아서 동작한다.

커넥션 풀 / 트랜잭션 / ORM(Base·Repository) / SQL 혼용을 제공한다.
개발자는 커넥션·풀·트랜잭션을 신경 쓰지 않고 ``query()`` / ``execute()``
또는 ``session_scope()`` 안의 Repository 만 사용하면 된다.
"""
from .base import Base
from .engine import (
    dispose_engine,
    get_engine,
    init_engine,
    session_scope,
)
from .errors import (
    DbConnectorError,
    DbError,
    NotFoundError,
    RequiredFieldError,
    ValidationError,
)
from .facade import execute, query, query_one
from .repository import Repository
from .settings import DbSettings
from .sql_loader import (
    SqlRepository,
    clear_sql_dirs,
    register_sql_dirs,
    registered_sql_dirs,
)

__version__ = "0.2.0"

__all__ = [
    "DbSettings",
    "Base",
    "Repository",
    "SqlRepository",
    "init_engine",
    "get_engine",
    "dispose_engine",
    "session_scope",
    # SQL 파사드 (세션/트랜잭션 자동)
    "query",
    "query_one",
    "execute",
    "register_sql_dirs",
    "registered_sql_dirs",
    "clear_sql_dirs",
    # 예외
    "DbConnectorError",
    "DbError",
    "NotFoundError",
    "ValidationError",
    "RequiredFieldError",
]
