"""pxa-db-connector 사용 설정.

이 패키지는 **설정 파일을 직접 읽지 않는다.** 설정 관리는 개발자(또는
pxa-common 같은 별도 패키지)의 몫이고, 여기서는 ``DbSettings`` 객체만
받아서 동작한다.

    from pxa_db_connector import DbSettings, init_engine

    init_engine(DbSettings(
        host=my_config["db"]["host"],
        password=my_config["db"]["password"],
        sql_dirs=["sql"],
    ))

연결은 **ODBC 가 기본**이다(``connector="odbc"``). ODBC 드라이버를 쓸 수
없는 환경이면 ``connector="native"`` 로 바꾸면 네이티브 드라이버를 쓴다.
어느 쪽이든 사용자 코드는 그대로다.

Tibero 는 odbc.ini 의 DSN 으로만 접속한다::

    DbSettings(dialect="tibero", dsn="tibero7", user="tibero", password="...")
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import quote_plus, urlencode

from .odbc_encoding import OdbcEncoding

ODBC = "odbc"
NATIVE = "native"

# dialect 별 SQLAlchemy 드라이버. 값이 없으면 그 조합을 지원하지 않는다.
_ODBC_DRIVERS = {
    "mariadb": "mariadb+pyodbc",
    "mysql": "mysql+pyodbc",
    "mssql": "mssql+pyodbc",
    "tibero": "tibero+pyodbc",     # pxa_db_connector.dialects.tibero
}
_NATIVE_DRIVERS = {
    "mariadb": "mariadb+pymysql",
    "mysql": "mysql+pymysql",
    "postgresql": "postgresql+psycopg",
}

# dialect 별 기본 ODBC 드라이버명 (odbc_driver 로 덮어쓸 수 있다)
_DEFAULT_ODBC_DRIVER_NAMES = {
    "mariadb": "MariaDB ODBC 3.2 Driver",
    "mysql": "MySQL ODBC 8.0 Unicode Driver",
    "mssql": "ODBC Driver 17 for SQL Server",
}

# DSN 접속만 지원하는 dialect (DSN-less 연결 문자열 키가 드라이버마다 다르다)
_DSN_ONLY_DIALECTS = {"tibero"}

# dialect 별 기본 ODBC 인코딩. 없으면 pyodbc 기본값(UTF-16LE 와이드 경로)을 쓴다.
# Tibero 는 벤더 가이드대로 송수신을 UTF-8(SQL_C_CHAR)로 통일해 Linux 에서
# 4바이트 문자(이모지)의 서로게이트 페어 처리 차이를 우회한다.
_DEFAULT_ODBC_ENCODING = {
    "tibero": OdbcEncoding.unified("utf-8"),
}
ODBC_ENCODING_OFF = "off"        # odbc_encoding="off" -> 기본 정책도 적용 안 함


@dataclass
class DbSettings:
    """DB 접속/풀 설정. dialect 만 바꾸면 DB 가 교체된다."""

    dialect: str = "mariadb"      # mariadb | mysql | mssql | tibero | postgresql | sqlite
    connector: str = ODBC         # odbc(기본) | native
    host: str = "localhost"
    port: int = 3306              # postgresql 5432 / mssql 1433
    user: str = "app"
    # repr 에서 제외한다 — 설정 객체가 로그에 찍혀도 비밀번호가 남지 않는다.
    password: str = field(default="changeme", repr=False)
    database: str = "appdb"

    # ---- 커넥션 풀 (개발자는 몰라도 됨) ----
    pool_size: int = 10
    max_overflow: int = 5
    pool_timeout: int = 30
    pool_recycle: int = 1800
    echo: bool = False

    # ---- ODBC 전용 ----
    odbc_driver: str = ""         # 비우면 dialect 기본 드라이버명 사용
    odbc_params: dict = field(default_factory=dict)
    dsn: str = ""                 # 지정하면 DSN 접속(host/port/database 무시). Tibero 필수
    # pyodbc 인코딩: ""=dialect 기본값, "off"=건드리지 않음, "utf-8" 등=송수신 통일
    odbc_encoding: str = ""
    odbc_metadata_decoding: str = ""   # SQL_WMETADATA(컬럼명) 디코딩. 필요할 때만 지정

    # ---- 애플리케이션 .sql 디렉토리 (init_engine 시 자동 등록) ----
    sql_dirs: list = field(default_factory=list)

    @property
    def is_sqlite(self) -> bool:
        return self.dialect == "sqlite"

    @property
    def uses_odbc(self) -> bool:
        return not self.is_sqlite and self.connector == ODBC

    @property
    def uses_dsn(self) -> bool:
        return self.uses_odbc and (
            bool(self.dsn) or self.dialect in _DSN_ONLY_DIALECTS
        )

    @property
    def odbc_encoding_policy(self) -> Optional[OdbcEncoding]:
        """커넥션마다 pyodbc 에 적용할 인코딩. 적용할 것이 없으면 None."""
        if not self.uses_odbc or self.odbc_encoding == ODBC_ENCODING_OFF:
            return None
        if self.odbc_encoding:
            policy = OdbcEncoding.unified(self.odbc_encoding)
        else:
            policy = _DEFAULT_ODBC_ENCODING.get(self.dialect, OdbcEncoding())
        if self.odbc_metadata_decoding:
            policy = OdbcEncoding(
                encoding=policy.encoding, char=policy.char, wchar=policy.wchar,
                metadata=self.odbc_metadata_decoding,
            )
        return policy if policy.enabled else None

    @property
    def driver(self) -> str:
        """dialect + connector 조합에 해당하는 SQLAlchemy 드라이버명."""
        table = _ODBC_DRIVERS if self.connector == ODBC else _NATIVE_DRIVERS
        driver = table.get(self.dialect)
        if driver is None:
            other = NATIVE if self.connector == ODBC else ODBC
            supported = ", ".join(sorted(table))
            raise ValueError(
                f"지원하지 않는 조합입니다: dialect={self.dialect!r} "
                f"connector={self.connector!r} (가능: {supported}). "
                f"connector={other!r} 로 바꾸거나 dialect 를 확인하세요."
            )
        return driver

    @property
    def url(self) -> str:
        """SQLAlchemy 연결 URL 을 dialect/connector 에 맞게 생성한다."""
        if self.is_sqlite:
            # database 는 파일 경로 (":memory:" 도 가능)
            return f"sqlite:///{self.database}"
        return self._url_with(quote_plus(self.password))

    @property
    def masked_url(self) -> str:
        """비밀번호를 가린 URL. 로그/에러메시지에는 이 값만 쓴다."""
        if self.is_sqlite:
            return self.url
        return self._url_with("***")

    def _url_with(self, password: str) -> str:
        if self.uses_dsn:
            return self._dsn_url(password)
        base = (
            f"{self.driver}://{quote_plus(self.user)}:{password}"
            f"@{self.host}:{self.port}/{self.database}"
        )
        if self.connector != ODBC:
            return base
        # pyodbc 는 ODBC 드라이버명/옵션을 query string 으로 받는다.
        driver_name = (
            self.odbc_driver
            or _DEFAULT_ODBC_DRIVER_NAMES.get(self.dialect, "")
        )
        params = {"driver": driver_name, **self.odbc_params}
        return f"{base}?{urlencode(params, quote_via=quote_plus)}"

    def _dsn_url(self, password: str) -> str:
        """DSN 접속 URL. host/port/database 대신 odbc.ini 의 DSN 이름을 쓴다.

        SQLAlchemy pyodbc 커넥터는 host 만 있고 database 가 없으면
        ``dsn=<host>;UID=..;PWD=..`` 연결 문자열을 만든다.
        """
        if not self.dsn:
            raise ValueError(
                f"dialect={self.dialect!r} 는 DSN 접속만 지원합니다. "
                "/etc/odbc.ini 에 DSN 을 만들고 DbSettings(dsn='...') 로 지정하세요."
            )
        base = f"{self.driver}://{quote_plus(self.user)}:{password}@{self.dsn}"
        if not self.odbc_params:
            return base
        return f"{base}?{urlencode(self.odbc_params, quote_via=quote_plus)}"
