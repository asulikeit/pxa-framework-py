"""pyodbc 문자 인코딩 정책.

pyodbc 는 기본적으로 문자열 파라미터를 SQL_C_WCHAR(UTF-16LE)로 보내고,
SQL_CHAR 는 UTF-8, SQL_WCHAR 는 UTF-16LE 로 디코딩한다. Windows 드라이버는
이 가정이 맞지만, Linux(unixODBC) 에서는 드라이버마다 SQLWCHAR 폭과
서로게이트 페어(4바이트 문자 = 이모지) 처리가 달라 깨질 수 있다.

``setencoding``/``setdecoding`` 은 커넥션마다 호출해야 하므로 SQLAlchemy 의
``connect`` 이벤트에서 적용한다. 개발자는 ``DbSettings(odbc_encoding=...)``
만 지정하면 된다.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


def is_wide_encoding(encoding: str) -> bool:
    """UTF-16/UTF-32 계열이면 True — SQL_C_WCHAR 버퍼로 주고받아야 한다."""
    normalized = encoding.lower().replace("_", "-")
    return normalized.startswith(("utf-16", "utf16", "utf-32", "utf32"))


@dataclass(frozen=True)
class OdbcEncoding:
    """커넥션마다 pyodbc 에 적용할 인코딩. 빈 문자열은 '건드리지 않음'."""

    encoding: str = ""            # setencoding  : str 파라미터 송신
    char: str = ""                # SQL_CHAR     : 수신 디코딩
    wchar: str = ""               # SQL_WCHAR    : 수신 디코딩 (NCHAR/NVARCHAR)
    metadata: str = ""            # SQL_WMETADATA: 컬럼명 등 메타데이터 디코딩

    @property
    def enabled(self) -> bool:
        return any((self.encoding, self.char, self.wchar, self.metadata))

    @classmethod
    def unified(cls, encoding: str, metadata: str = "") -> "OdbcEncoding":
        """송수신을 한 인코딩으로 통일한다.

        UTF-16/32 계열은 SQL_CHAR(바이트 문자열) 디코딩에 쓸 수 없으므로
        SQL_CHAR 는 pyodbc 기본값(UTF-8)으로 둔다.
        """
        return cls(
            encoding=encoding,
            char="" if is_wide_encoding(encoding) else encoding,
            wchar=encoding,
            metadata=metadata,
        )


def apply_odbc_encoding(
    dbapi_connection: Any, dbapi_module: Any, policy: OdbcEncoding
) -> None:
    """pyodbc Connection 하나에 인코딩 정책을 적용한다."""

    def options(encoding: str) -> dict:
        # pyodbc 는 UTF-16 만 SQL_C_WCHAR 로 추론하므로 UTF-32 는 명시한다.
        # (ctype=None 은 TypeError 이므로 필요할 때만 넘긴다)
        if is_wide_encoding(encoding):
            return {"encoding": encoding, "ctype": dbapi_module.SQL_WCHAR}
        return {"encoding": encoding}

    if policy.char:
        dbapi_connection.setdecoding(dbapi_module.SQL_CHAR, encoding=policy.char)
    if policy.wchar:
        dbapi_connection.setdecoding(dbapi_module.SQL_WCHAR, **options(policy.wchar))
    if policy.metadata:
        dbapi_connection.setdecoding(
            dbapi_module.SQL_WMETADATA, encoding=policy.metadata
        )
    if policy.encoding:
        dbapi_connection.setencoding(**options(policy.encoding))


def install_odbc_encoding(engine: Any, policy: Optional[OdbcEncoding]) -> None:
    """엔진이 새 커넥션을 만들 때마다 정책을 적용하도록 이벤트를 건다."""
    if policy is None or not policy.enabled:
        return
    from sqlalchemy import event

    dbapi_module = engine.dialect.dbapi

    @event.listens_for(engine, "connect")
    def _apply(dbapi_connection, _connection_record):
        apply_odbc_encoding(dbapi_connection, dbapi_module, policy)
