"""DB 패키지 공개 API.

주니어 개발자는 보통 ``query / query_one / execute`` (SQL 파일 실행)와
``Repository``(ORM CRUD), ``session_scope``(트랜잭션 묶기)만 사용한다.
커넥션 풀(QueuePool)/드라이버(pyodbc 등)는 프레임워크가 은닉 관리한다.
"""
from .base import Base
from .engine import (
    dispose_engine,
    get_engine,
    init_engine,
    session_scope,
)
from .facade import execute, query, query_one
from .repository import Repository
from .sql_loader import SqlRepository, register_sql_dirs

__all__ = [
    "Base",
    "Repository",
    "SqlRepository",
    "register_sql_dirs",
    "query",
    "query_one",
    "execute",
    "init_engine",
    "get_engine",
    "dispose_engine",
    "session_scope",
]
