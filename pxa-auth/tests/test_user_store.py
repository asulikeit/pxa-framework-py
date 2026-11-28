"""사용자 저장소(DB 추상화) 테스트.

외부 DB 서버에는 붙지 않는다. SQL 생성 규칙은 방언(dialect)만 바꿔가며
검사하고, 동작 검증은 내장 엔진/인메모리 저장소로 한다.
"""
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.mysql import dialect as mysql_dialect

from pxa_auth import (
    InMemoryUserStore,
    SqlUserStore,
    UserDbSettings,
    hash_password,
    make_authenticator,
)

_PASSWORD = "s3cret!"


@pytest.fixture()
def settings() -> UserDbSettings:
    return UserDbSettings(session_columns=("id", "username", "roles"))


@pytest.fixture()
def memory_store(settings) -> InMemoryUserStore:
    return InMemoryUserStore({
        "alice": {
            "id": 1,
            "username": "alice",
            "roles": "user",
            "password_hash": hash_password(_PASSWORD),
            "is_active": True,
        },
        "bob": {
            "id": 2,
            "username": "bob",
            "roles": "user",
            "password_hash": hash_password(_PASSWORD),
            "is_active": False,
        },
    })


# ---- 설정 / DB 추상화 ----

def test_postgresql_is_the_default():
    cfg = UserDbSettings()
    assert cfg.dialect == "postgresql"
    assert cfg.url.startswith("postgresql+psycopg://")


def test_switching_to_mariadb_changes_url_only():
    # dialect 만 바꾸면 DB 가 교체된다 (사용자 코드는 그대로)
    cfg = UserDbSettings(dialect="mariadb", port=3306, host="h",
                         user="u", password="p", database="d")
    assert cfg.url == "mariadb+pymysql://u:p@h:3306/d"


def test_odbc_connector_is_available():
    cfg = UserDbSettings(dialect="mariadb", connector="odbc", port=3306)
    assert cfg.url.startswith("mariadb+pyodbc://")
    assert "driver=MariaDB+ODBC+3.2+Driver" in cfg.url


def test_password_is_hidden_in_url_and_repr():
    cfg = UserDbSettings(password=_PASSWORD)
    assert _PASSWORD not in cfg.masked_url
    assert _PASSWORD not in repr(cfg)


def test_unsupported_combination_raises():
    with pytest.raises(ValueError):
        UserDbSettings(dialect="postgresql", connector="odbc").url


# ---- SQL 생성 (인젝션 방지 / 방언별 인용) ----

def test_query_uses_bind_parameter_for_username(settings):
    store = SqlUserStore(settings, engine=create_engine("sqlite://"))
    assert ":username" in store._sql
    assert "'" not in store._sql


class _DialectOnlyEngine:
    """SQL 생성 규칙만 볼 때 쓰는 최소 엔진 (드라이버 설치 불필요)."""

    def __init__(self, dialect):
        self.dialect = dialect


def test_identifiers_are_quoted_per_dialect(settings):
    sqlite_sql = SqlUserStore(
        settings, engine=create_engine("sqlite://")
    )._sql
    mariadb_sql = SqlUserStore(
        settings, engine=_DialectOnlyEngine(mysql_dialect())
    )._sql
    assert '"pxa_user"' in sqlite_sql          # 표준 인용부호
    assert "`pxa_user`" in mariadb_sql         # MariaDB 인용부호


def test_malicious_column_name_is_rejected(settings):
    settings.table = "users; DROP TABLE users"
    with pytest.raises(ValueError, match="식별자"):
        SqlUserStore(settings, engine=create_engine("sqlite://"))


# ---- 조회 동작 (내장 엔진, 외부 DB 없음) ----

@pytest.fixture()
def sql_store(settings):
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE pxa_user (id INTEGER, username TEXT, roles TEXT,"
            " password_hash TEXT, is_active INTEGER)"
        ))
        conn.execute(
            text("INSERT INTO pxa_user VALUES (1,'alice','user',:h,1)"),
            {"h": hash_password(_PASSWORD)},
        )
    return SqlUserStore(settings, engine=engine)


def test_find_by_username_returns_row(sql_store):
    user = sql_store.find_by_username("alice")
    assert user["username"] == "alice"
    assert user["password_hash"].startswith("pbkdf2_")


def test_find_by_username_returns_none_when_absent(sql_store):
    assert sql_store.find_by_username("nobody") is None


def test_injection_attempt_finds_nothing(sql_store):
    assert sql_store.find_by_username("alice' OR '1'='1") is None


# ---- 인증 콜백 ----

def test_authenticator_accepts_valid_password(memory_store, settings):
    session = make_authenticator(memory_store, settings)("alice", _PASSWORD)
    assert session == {"id": 1, "username": "alice", "roles": "user"}


def test_password_hash_never_reaches_the_session(memory_store, settings):
    session = make_authenticator(memory_store, settings)("alice", _PASSWORD)
    assert "password_hash" not in session
    assert _PASSWORD not in str(session)


def test_authenticator_rejects_wrong_password(memory_store, settings):
    assert make_authenticator(memory_store, settings)("alice", "nope") is None


def test_authenticator_rejects_unknown_user(memory_store, settings):
    assert make_authenticator(memory_store, settings)("ghost", _PASSWORD) is None


def test_inactive_account_cannot_log_in(memory_store, settings):
    assert make_authenticator(memory_store, settings)("bob", _PASSWORD) is None


def test_active_check_can_be_disabled(memory_store, settings):
    settings.active_column = None
    assert make_authenticator(memory_store, settings)("bob", _PASSWORD)


def test_sql_store_authenticates(sql_store, settings):
    session = make_authenticator(sql_store, settings)("alice", _PASSWORD)
    assert session["username"] == "alice"
