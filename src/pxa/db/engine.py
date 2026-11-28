"""DB 엔진 / 커넥션풀 추상화 (요구사항 2, 8, 9, 10).

- config.db.dialect 만 바꾸면 PostgreSQL <-> MariaDB <-> MSSQL <-> sqlite 가 교체된다.
  (mssql 은 pyodbc 드라이버 사용: pip install "pxa-framework[mssql]")
- 커넥션 풀은 SQLAlchemy QueuePool 로 내부 관리된다(주니어는 몰라도 됨).
  sqlite 는 풀 옵션을 적용하지 않는다(테스트/개발용).
- 트랜잭션 컨텍스트(session_scope)에서 예외 발생 시 자동 rollback.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from ..config import DbConfig
from ..exceptions import DbError
from .sql_loader import register_sql_dirs

logger = logging.getLogger("pxa")

_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def _engine_kwargs(cfg: DbConfig) -> dict:
    """dialect 별 create_engine 옵션(커넥션 풀 포함)을 구성한다."""
    kwargs: dict = {"echo": cfg.echo, "future": True}
    if cfg.is_sqlite:
        # sqlite 는 QueuePool 옵션(pool_size 등)을 받지 않는다.
        kwargs["connect_args"] = {"check_same_thread": False}
        return kwargs
    kwargs.update(
        poolclass=QueuePool,            # 커넥션 풀 명시 (요구사항 9)
        pool_size=cfg.pool_size,        # 커넥션 풀 크기
        max_overflow=cfg.max_overflow,
        pool_timeout=cfg.pool_timeout,
        pool_recycle=cfg.pool_recycle,  # 오래된 커넥션 재활용
        pool_pre_ping=True,             # 끊긴 커넥션 자동 감지
    )
    if cfg.dialect == "mssql":
        # pyodbc 대량 INSERT 성능 최적화
        kwargs["fast_executemany"] = True
    return kwargs


def init_engine(cfg: DbConfig) -> Engine:
    """애플리케이션 시작 시 1회 호출. 풀 설정과 함께 엔진을 생성한다."""
    global _engine, _SessionFactory
    if _engine is not None:
        return _engine

    # config(db.sql_dirs)에 적힌 애플리케이션 SQL 디렉토리를 자동 등록
    if cfg.sql_dirs:
        register_sql_dirs(*cfg.sql_dirs)

    _engine = create_engine(cfg.url, **_engine_kwargs(cfg))
    _SessionFactory = sessionmaker(
        bind=_engine, autoflush=False, expire_on_commit=False, future=True
    )
    logger.info(
        "DB 엔진 초기화: dialect=%s host=%s pool_size=%s",
        cfg.dialect, cfg.host, "-" if cfg.is_sqlite else cfg.pool_size,
    )
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        raise DbError("DB 엔진이 초기화되지 않았습니다. init_engine()을 먼저 호출하세요.")
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """트랜잭션 단위 세션 컨텍스트 (요구사항 8).

    정상 종료 시 commit, 예외 발생 시 rollback 후 예외를 재전파한다.
    커넥션은 컨텍스트 종료 시 풀로 자동 반환된다.
    """
    if _SessionFactory is None:
        raise DbError("DB 세션 팩토리가 초기화되지 않았습니다.")
    session = _SessionFactory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("트랜잭션 롤백")
        raise
    finally:
        session.close()


def dispose_engine() -> None:
    """앱 종료 시 호출. 풀의 모든 커넥션을 정리한다."""
    global _engine, _SessionFactory
    if _engine is not None:
        _engine.dispose()
        logger.info("DB 엔진 dispose 완료")
    _engine = None
    _SessionFactory = None
