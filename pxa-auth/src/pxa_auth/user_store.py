"""사용자 저장소 (DB 추상화).

사용자 정보는 DB 에 저장한다. 기본 DB 는 **PostgreSQL** 이고, 설정의
``dialect`` 만 바꾸면 MariaDB 등으로 교체된다. 주니어 개발자는 이 설정을
바꾸지 않고, 공통기능이 제공하는 값을 그대로 쓴다.

    from pxa_auth import AuthSettings, UserDbSettings, init_auth

    init_auth(
        AuthSettings(cookie_secure=True),
        user_db=UserDbSettings(host="db", password=...),   # 기본 postgresql
    )
    # 이후 build_auth_router() 에 authenticator 를 넘기지 않으면
    # DB 사용자 저장소로 자동 인증한다.

DB 접근은 ``UserStore`` 프로토콜 뒤에 숨어 있으므로, 사내 SSO/LDAP 등
다른 저장소를 쓰려면 같은 인터페이스를 구현해 주입하면 된다.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol, runtime_checkable
from urllib.parse import quote_plus, urlencode

from .security import hash_password, verify_password

logger = logging.getLogger("pxa_auth")

# dialect + connector -> SQLAlchemy 드라이버
_DRIVERS = {
    ("postgresql", "native"): "postgresql+psycopg",
    ("mariadb", "native"): "mariadb+pymysql",
    ("mysql", "native"): "mysql+pymysql",
    ("mariadb", "odbc"): "mariadb+pyodbc",
    ("mysql", "odbc"): "mysql+pyodbc",
    ("mssql", "odbc"): "mssql+pyodbc",
}
_DEFAULT_ODBC_DRIVER_NAMES = {
    "mariadb": "MariaDB ODBC 3.2 Driver",
    "mysql": "MySQL ODBC 8.0 Unicode Driver",
    "mssql": "ODBC Driver 17 for SQL Server",
}

_dummy_hash: Optional[str] = None


def _timing_equalizer() -> str:
    """사용자를 못 찾았을 때도 해시 검증에 같은 시간을 쓰기 위한 더미 해시.

    import 를 느리게 하지 않도록 처음 필요할 때 한 번만 만든다.
    """
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("pxa-timing-equalizer")
    return _dummy_hash


@runtime_checkable
class UserStore(Protocol):
    """사용자 조회 규약. 구현체는 DB 종류를 감춘다."""

    def find_by_username(self, username: str) -> Optional[dict[str, Any]]:
        """사용자 1명을 dict 로 반환한다. 없으면 None."""
        ...


@dataclass
class UserDbSettings:
    """사용자 DB 접속 설정. dialect 만 바꾸면 DB 가 교체된다."""

    dialect: str = "postgresql"   # postgresql(기본) | mariadb | mysql | mssql
    connector: str = "native"     # native | odbc
    host: str = "localhost"
    port: int = 5432              # mariadb 3306 / mssql 1433
    user: str = "app"
    # repr 에서 제외한다 — 설정 객체가 로그에 찍혀도 비밀번호가 남지 않는다.
    password: str = field(default="changeme", repr=False)
    database: str = "appdb"

    # ---- 커넥션 풀 (개발자는 몰라도 됨) ----
    pool_size: int = 5
    max_overflow: int = 5
    pool_recycle: int = 1800

    # ---- ODBC 전용 ----
    odbc_driver: str = ""
    odbc_params: dict = field(default_factory=dict)

    # ---- 사용자 테이블 매핑 ----
    table: str = "pxa_user"
    username_column: str = "username"
    password_column: str = "password_hash"
    active_column: Optional[str] = "is_active"
    # 로그인 후 세션에 담을 컬럼 (비밀번호 해시는 절대 넣지 않는다)
    session_columns: tuple[str, ...] = ("id", "username", "roles")

    @property
    def driver(self) -> str:
        driver = _DRIVERS.get((self.dialect, self.connector))
        if driver is None:
            supported = ", ".join(f"{d}+{c}" for d, c in sorted(_DRIVERS))
            raise ValueError(
                f"지원하지 않는 조합입니다: dialect={self.dialect!r} "
                f"connector={self.connector!r} (가능: {supported})."
            )
        return driver

    @property
    def url(self) -> str:
        return self._url_with(quote_plus(self.password))

    @property
    def masked_url(self) -> str:
        """비밀번호를 가린 URL. 로그/에러메시지에는 이 값만 쓴다."""
        return self._url_with("***")

    def _url_with(self, password: str) -> str:
        base = (
            f"{self.driver}://{quote_plus(self.user)}:{password}"
            f"@{self.host}:{self.port}/{self.database}"
        )
        if self.connector != "odbc":
            return base
        driver_name = (
            self.odbc_driver
            or _DEFAULT_ODBC_DRIVER_NAMES.get(self.dialect, "")
        )
        params = {"driver": driver_name, **self.odbc_params}
        return f"{base}?{urlencode(params, quote_via=quote_plus)}"


def _checked_identifier(name: str) -> str:
    """설정에서 온 테이블/컬럼명을 SQL 에 넣기 전에 검사한다."""
    if not name or not name.replace("_", "").isalnum():
        raise ValueError(f"식별자에 쓸 수 없는 이름입니다: {name!r}")
    return name


class SqlUserStore:
    """관계형 DB 사용자 저장소. SQLAlchemy 커넥션 풀을 내부에서 관리한다."""

    def __init__(self, settings: UserDbSettings, engine: Any = None):
        self._settings = settings
        self._engine = engine if engine is not None else self._build_engine()
        self._sql = self._build_sql()

    def _build_engine(self):
        try:
            from sqlalchemy import create_engine
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "DB 사용자 저장소에는 SQLAlchemy 가 필요합니다: "
                'pip install "pxa-auth[userdb]"'
            ) from exc
        cfg = self._settings
        logger.info("사용자 DB 연결: %s", cfg.masked_url)
        return create_engine(
            cfg.url,
            pool_size=cfg.pool_size,
            max_overflow=cfg.max_overflow,
            pool_recycle=cfg.pool_recycle,
            pool_pre_ping=True,
            future=True,
        )

    def _build_sql(self) -> str:
        """식별자는 DB 방언에 맞게 인용하고, 값은 바인드 파라미터로만 넘긴다."""
        cfg = self._settings
        columns = {
            *cfg.session_columns, cfg.username_column, cfg.password_column,
        }
        if cfg.active_column:
            columns.add(cfg.active_column)
        # 방언별 인용부호(PostgreSQL "x" / MariaDB `x`)를 SQLAlchemy 가 붙인다.
        # 항상 인용해 설정한 이름 그대로 매칭되게 한다.
        quote = self._engine.dialect.identifier_preparer.quote_identifier
        selected = ", ".join(
            quote(_checked_identifier(c)) for c in sorted(columns)
        )
        return (
            f"SELECT {selected} "
            f"FROM {quote(_checked_identifier(cfg.table))} "
            f"WHERE {quote(_checked_identifier(cfg.username_column))} "
            "= :username"
        )

    def find_by_username(self, username: str) -> Optional[dict[str, Any]]:
        from sqlalchemy import text

        with self._engine.connect() as conn:
            # 값은 항상 바인드 파라미터로 넘긴다 (SQL 인젝션 방지)
            row = conn.execute(
                text(self._sql), {"username": username}
            ).mappings().first()
        return dict(row) if row else None

    def close(self) -> None:
        self._engine.dispose()


class InMemoryUserStore:
    """개발/테스트용 저장소. 운영에서는 SqlUserStore 를 쓴다."""

    def __init__(self, users: dict[str, dict[str, Any]]):
        self._users = users

    def find_by_username(self, username: str) -> Optional[dict[str, Any]]:
        return self._users.get(username)


def make_authenticator(store: UserStore, settings: UserDbSettings):
    """사용자 저장소로 (username, password) 를 검증하는 콜백을 만든다.

    성공하면 세션에 담을 dict 를, 실패하면 None 을 반환한다.
    비밀번호 해시는 세션에 절대 포함하지 않는다.
    """

    def authenticate(username: str, password: str) -> Optional[dict[str, Any]]:
        user = store.find_by_username(username)
        # 사용자가 없어도 해시 검증을 수행해 응답시간으로 존재 여부가 새지 않게 한다.
        stored = (user or {}).get(settings.password_column) or _timing_equalizer()
        matched = verify_password(password, stored)
        if user is None or not matched:
            return None
        if settings.active_column and not user.get(settings.active_column, True):
            logger.info("비활성 계정 로그인 시도: %s", username)
            return None
        return {
            column: user[column]
            for column in settings.session_columns
            if column in user
        }

    return authenticate
