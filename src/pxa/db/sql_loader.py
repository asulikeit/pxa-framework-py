"""Raw SQL 실행기 (요구사항 7).

복잡한 DB 작업은 .sql 파일로 분리해 관리한다.
- 기본 SQL 디렉토리: ``pxa/db/sql`` (패키지 동봉)
- 애플리케이션은 자체 SQL 디렉토리를 추가 등록할 수 있다.
- 파일명(확장자 제외)을 key 로 SQL 을 호출한다.
- 바인드 파라미터는 ``:name`` 형식을 사용한다(SQL 인젝션 방지).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("pxa")

# 패키지 동봉 기본 SQL 디렉토리
_DEFAULT_SQL_DIR = Path(__file__).parent / "sql"

# 애플리케이션이 등록한 SQL 디렉토리 (config: db.sql_dirs 로 자동 등록됨)
_registered_dirs: list[Path] = []


def register_sql_dirs(*dirs: str | Path) -> None:
    """애플리케이션 SQL 디렉토리를 전역 등록한다.

    보통은 config(db.sql_dirs)에 경로만 적으면 앱 시작 시 자동 등록되므로
    개발자가 직접 호출할 일은 드물다.
    """
    for d in dirs:
        path = Path(d)
        if path not in _registered_dirs:
            _registered_dirs.append(path)
            logger.info("SQL 디렉토리 등록: %s", path)


class SqlRepository:
    """디렉토리에서 .sql 파일을 읽어 실행하는 리포지토리."""

    def __init__(self, session: Session, sql_dirs: Optional[list[Path]] = None):
        self.session = session
        self._dirs: list[Path] = [_DEFAULT_SQL_DIR, *_registered_dirs]
        if sql_dirs:
            self._dirs.extend(Path(d) for d in sql_dirs)
        self._cache: dict[str, str] = {}

    def _resolve(self, name: str) -> str:
        if name in self._cache:
            return self._cache[name]
        for base in self._dirs:
            candidate = base / f"{name}.sql"
            if candidate.is_file():
                sql = candidate.read_text(encoding="utf-8")
                self._cache[name] = sql
                return sql
        raise FileNotFoundError(f"SQL 파일을 찾을 수 없습니다: {name}.sql")

    # name 은 positional-only(/) — SQL 바인드 파라미터 :name 과 충돌하지 않는다.
    def query(self, name: str, /, **params: Any) -> list[dict]:
        """SELECT 류. 결과를 dict 리스트로 반환한다."""
        sql = self._resolve(name)
        rows = self.session.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

    def query_one(self, name: str, /, **params: Any) -> Optional[dict]:
        rows = self.query(name, **params)
        return rows[0] if rows else None

    def execute(self, name: str, /, **params: Any) -> int:
        """INSERT/UPDATE/DELETE 류. 영향받은 행 수를 반환한다."""
        sql = self._resolve(name)
        result = self.session.execute(text(sql), params)
        return result.rowcount
