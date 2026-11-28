"""DB 엔진 / 커넥션풀 / 트랜잭션 관리.

- 커넥션 풀은 SQLAlchemy QueuePool 로 내부 관리한다(개발자는 몰라도 됨).
- ``session_scope()`` 는 트랜잭션 단위 컨텍스트로, 예외 발생 시 자동 rollback
  하고 커넥션을 풀로 반환한다.
- sqlite 는 풀 옵션을 적용하지 않는다(개발·테스트용).
- ODBC 인코딩 정책(``DbSettings.odbc_encoding``)은 풀이 새 커넥션을 만들 때마다
  적용된다.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from .dialects import register_dialects
from .errors import DbConnectorError, DbError
from .odbc_encoding import install_odbc_encoding
from .settings import DbSettings
from .sql_loader import register_sql_dirs

logger = logging.getLogger("pxa_db_connector")

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def _engine_kwargs(settings: DbSettings) -> dict:
    """dialect 별 create_engine 옵션(커넥션 풀 포함)을 구성한다."""
    kwargs: dict = {"echo": settings.echo, "future": True}
    if settings.is_sqlite:
        # sqlite 는 QueuePool 옵션(pool_size 등)을 받지 않는다.
        kwargs["connect_args"] = {"check_same_thread": False}
        return kwargs
    kwargs.update(
        poolclass=QueuePool,                    # 커넥션 풀 명시
        pool_size=settings.pool_size,           # 커넥션 풀 크기
        max_overflow=settings.max_overflow,
        pool_timeout=settings.pool_timeout,
        pool_recycle=settings.pool_recycle,     # 오래된 커넥션 재활용
        pool_pre_ping=True,                     # 끊긴 커넥션 자동 감지
    )
    return kwargs


def init_engine(settings: Optional[DbSettings] = None) -> Engine:
    """앱 시작 시 1회 호출. 풀 설정과 함께 엔진을 생성한다.

    ``settings.sql_dirs`` 가 있으면 SQL 디렉토리도 함께 등록한다.
    """
    global _engine, _session_factory
    if _engine is not None:
        return _engine

    settings = settings or DbSettings()
    if settings.sql_dirs:
        register_sql_dirs(*settings.sql_dirs)

    register_dialects()                       # tibero+pyodbc
    encoding = settings.odbc_encoding_policy
    _engine = create_engine(settings.url, **_engine_kwargs(settings))
    install_odbc_encoding(_engine, encoding)  # 커넥션마다 setencoding/setdecoding
    _session_factory = sessionmaker(
        bind=_engine, autoflush=False, expire_on_commit=False, future=True
    )
    logger.info(
        "DB 엔진 초기화: url=%s connector=%s pool_size=%s odbc_encoding=%s",
        settings.masked_url,                  # 비밀번호는 로그에 남기지 않는다
        "-" if settings.is_sqlite else settings.connector,
        "-" if settings.is_sqlite else settings.pool_size,
        encoding or "-",
    )
    return _engine


def get_engine() -> Engine:
    """초기화된 엔진을 반환한다."""
    if _engine is None:
        raise DbError("DB 엔진이 초기화되지 않았습니다. init_engine() 을 먼저 호출하세요.")
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """트랜잭션 단위 세션 컨텍스트.

    정상 종료 시 commit, 예외 발생 시 rollback 후 예외를 재전파한다.
    커넥션은 컨텍스트 종료 시 풀로 자동 반환된다.
    """
    if _session_factory is None:
        raise DbError("DB 세션 팩토리가 초기화되지 않았습니다.")
    session = _session_factory()
    try:
        yield session
        session.commit()
    except DbConnectorError as exc:
        # 검증 실패/데이터 없음 등 예상된 예외는 트레이스백 없이 기록한다.
        session.rollback()
        logger.info("트랜잭션 롤백: %s %s", exc.code, exc.message)
        raise
    except Exception:
        session.rollback()
        logger.exception("트랜잭션 롤백")
        raise
    finally:
        session.close()


def dispose_engine() -> None:
    """앱 종료 시 호출. 풀의 모든 커넥션을 정리한다."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
        logger.info("DB 엔진 dispose 완료")
    _engine = None
    _session_factory = None
