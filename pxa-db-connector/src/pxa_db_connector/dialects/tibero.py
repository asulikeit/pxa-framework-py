"""Tibero SQLAlchemy dialect (pyodbc).

Tibero 는 Oracle 호환 SQL(DUAL, ROWNUM, SEQUENCE)을 쓰므로 OracleDialect 의
SQL 컴파일러를 재사용하고, Oracle 전용 연결/조회 로직만 바꾼다.

- 서버 버전을 Oracle 11.2 로 간주한다 -> LIMIT/OFFSET 은 ROWNUM 서브쿼리,
  식별자 최대 30자, IDENTITY 미사용. (FETCH FIRST 지원 여부와 무관하게 안전)
- RETURNING ... INTO 는 pyodbc 가 지원하지 않으므로 끈다.
- Oracle 전용 초기화 질의(v$parameter, sys_context)를 피한다.

주의: ORM 모델의 PK 자동채번은 ``Sequence`` 가 필요하다(IDENTITY 비사용).
"""
from __future__ import annotations

from sqlalchemy.connectors.pyodbc import PyODBCConnector
from sqlalchemy.dialects.oracle.base import OracleDialect

# OracleDialect 가 기능 판단에 쓰는 가상 버전
_ORACLE_COMPAT_VERSION = (11, 2)


class TiberoDialect_pyodbc(PyODBCConnector, OracleDialect):
    name = "tibero"
    driver = "pyodbc"
    supports_statement_cache = True

    # pyodbc 는 Oracle 식 'RETURNING ... INTO :out' 바인드를 지원하지 않는다.
    insert_returning = False
    update_returning = False
    delete_returning = False

    supports_identity_columns = False
    _supports_offset_fetch = False

    def __init__(self, **kwargs):
        # 연결 전(컴파일만 할 때)에도 ROWNUM 방식이 되도록 고정한다.
        kwargs.setdefault("enable_offset_fetch", False)
        super().__init__(**kwargs)

    def _get_server_version_info(self, connection):
        return _ORACLE_COMPAT_VERSION

    def _get_effective_compat_server_version_info(self, connection):
        return _ORACLE_COMPAT_VERSION

    def _get_default_schema_name(self, connection):
        return self.normalize_name(
            connection.exec_driver_sql("SELECT USER FROM DUAL").scalar()
        )


dialect = TiberoDialect_pyodbc
