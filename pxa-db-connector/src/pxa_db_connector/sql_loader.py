"""Raw SQL 실행기 (ORM 과 SQL 혼용).

복잡한 DB 작업은 .sql 파일로 분리해 관리한다.
- 기본 SQL 디렉토리: ``pxa_db_connector/sql`` (패키지 동봉)
- 애플리케이션 SQL 디렉토리는 ``register_sql_dirs()`` 로 전역 등록한다.
  등록해 두면 ``pxa_db_connector.query()`` 같은 파사드에서 파일명만으로
  찾을 수 있다.
- 파일명(확장자 제외)을 key 로 호출한다.
- 바인드 파라미터는 콜론 표기법을 사용한다(SQL 인젝션 방지).

검색 순서: 인스턴스 지정 디렉토리 -> 전역 등록 디렉토리 -> 패키지 동봉
(애플리케이션 SQL 이 프레임워크 기본 SQL 을 덮어쓸 수 있다)
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("pxa_db_connector")

# 패키지 동봉 기본 SQL 디렉토리
_DEFAULT_SQL_DIR = Path(__file__).parent / "sql"

# 애플리케이션이 등록한 SQL 디렉토리 (전역)
_registered_dirs: list[Path] = []


def register_sql_dirs(*dirs: Any) -> None:
    """애플리케이션 .sql 디렉토리를 전역 등록한다(앱 시작 시 1회).

        register_sql_dirs("sql", "sql/report")
    """
    for directory in dirs:
        path = Path(directory)
        if path not in _registered_dirs:
            _registered_dirs.append(path)
            logger.info("SQL 디렉토리 등록: %s", path)


def registered_sql_dirs() -> list[Path]:
    """등록된 SQL 디렉토리 목록."""
    return list(_registered_dirs)


def clear_sql_dirs() -> None:
    """등록된 SQL 디렉토리를 모두 해제한다(테스트/재설정용)."""
    _registered_dirs.clear()


class SqlRepository:
    """디렉토리에서 .sql 파일을 읽어 실행하는 리포지토리."""

    def __init__(self, session: Session, sql_dirs: Optional[list] = None):
        self.session = session
        self._instance_dirs = [Path(d) for d in (sql_dirs or [])]
        self._cache: dict[str, str] = {}

    def _search_dirs(self) -> list[Path]:
        # 인스턴스 지정 -> 전역 등록 -> 패키지 동봉 순으로 탐색
        return [*self._instance_dirs, *_registered_dirs, _DEFAULT_SQL_DIR]

    def _resolve(self, name: str) -> str:
        if name in self._cache:
            return self._cache[name]
        for base in self._search_dirs():
            candidate = base / f"{name}.sql"
            if candidate.is_file():
                sql = candidate.read_text(encoding="utf-8")
                self._cache[name] = sql
                return sql
        raise FileNotFoundError(
            f"SQL 파일을 찾을 수 없습니다: {name}.sql "
            f"(검색 경로: {[str(p) for p in self._search_dirs()]})"
        )

    def query(self, name: str, /, **params: Any) -> list[dict]:
        """SELECT 류. 결과를 dict 리스트로 반환한다."""
        rows = self.session.execute(text(self._resolve(name)), params)
        return [dict(r) for r in rows.mappings().all()]

    def query_one(self, name: str, /, **params: Any) -> Optional[dict]:
        rows = self.query(name, **params)
        return rows[0] if rows else None

    def execute(self, name: str, /, **params: Any) -> int:
        """INSERT/UPDATE/DELETE 류. 영향받은 행 수를 반환한다."""
        result = self.session.execute(text(self._resolve(name)), params)
        return result.rowcount
