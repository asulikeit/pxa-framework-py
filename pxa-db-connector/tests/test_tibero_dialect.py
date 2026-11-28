"""Tibero 설정 / dialect 테스트 — Tibero 서버 없이 검증한다.

실서버 왕복(이모지 포함)은 ``scripts/verify_tibero_emoji.py`` 로 확인한다.
"""
import pytest
from sqlalchemy import Column, Integer, MetaData, Sequence, String, Table, create_engine, select, text
from sqlalchemy.schema import CreateTable

from pxa_db_connector import DbSettings
from pxa_db_connector.dialects import register_dialects
from pxa_db_connector.engine import _engine_kwargs
from pxa_db_connector.odbc_encoding import install_odbc_encoding


@pytest.fixture()
def tibero_engine():
    register_dialects()
    return create_engine("tibero+pyodbc://u:p@tibero7")


def memo_table():
    return Table(
        "memo", MetaData(),
        Column("id", Integer, Sequence("memo_seq"), primary_key=True),
        Column("body", String(200)),
    )


# ---- DbSettings -----------------------------------------------------------
def test_tibero_url_is_dsn_based():
    cfg = DbSettings(dialect="tibero", dsn="tibero7", user="u", password="p@ss")
    assert cfg.url == "tibero+pyodbc://u:p%40ss@tibero7"
    assert cfg.uses_dsn is True


def test_tibero_masked_url_hides_password():
    cfg = DbSettings(dialect="tibero", dsn="tibero7", user="u", password="s3cret!")
    assert "s3cret" not in cfg.masked_url
    assert cfg.masked_url == "tibero+pyodbc://u:***@tibero7"


def test_tibero_requires_dsn():
    with pytest.raises(ValueError, match="DSN"):
        DbSettings(dialect="tibero").url


def test_tibero_native_is_unsupported():
    with pytest.raises(ValueError, match="odbc"):
        DbSettings(dialect="tibero", connector="native", dsn="t").url


def test_dsn_also_works_for_other_odbc_dialects():
    cfg = DbSettings(dialect="mssql", dsn="mydsn", user="u", password="p")
    assert cfg.url == "mssql+pyodbc://u:p@mydsn"


def test_dsn_is_ignored_for_native_connector():
    cfg = DbSettings(connector="native", dsn="mydsn", host="h", port=3306,
                     user="u", password="p", database="d")
    assert cfg.url == "mariadb+pymysql://u:p@h:3306/d"


def test_dsn_url_carries_extra_odbc_params():
    cfg = DbSettings(dialect="tibero", dsn="t", user="u", password="p",
                     odbc_params={"ansi": "false"})
    assert cfg.url == "tibero+pyodbc://u:p@t?ansi=false"


# ---- 연결 문자열 / SQL 컴파일 --------------------------------------------
def test_connect_string_uses_dsn_and_quotes_password():
    register_dialects()
    cfg = DbSettings(dialect="tibero", dsn="tibero7", user="u", password="p;x")
    engine = create_engine(cfg.url)
    args, _ = engine.dialect.create_connect_args(engine.url)
    assert args == ("dsn=tibero7;UID=u;PWD={p;x}",)


def test_dialect_flags(tibero_engine):
    d = tibero_engine.dialect
    assert (d.name, d.driver) == ("tibero", "pyodbc")
    assert not (d.insert_returning or d.update_returning or d.delete_returning)
    assert d.supports_identity_columns is False
    assert d.supports_sequences is True


def test_limit_offset_uses_rownum_not_fetch_first(tibero_engine):
    sql = str(select(memo_table()).limit(10).offset(5).compile(tibero_engine))
    assert "ROWNUM" in sql
    assert "FETCH" not in sql


def test_insert_has_no_returning_and_uses_sequence(tibero_engine):
    t = memo_table()
    assert "RETURNING" not in str(t.insert().values(body="x").compile(tibero_engine))
    ddl = str(CreateTable(t).compile(tibero_engine))
    assert "CREATE TABLE memo" in ddl and "VARCHAR2(200" in ddl


# ---- initialize / 핑 / 인코딩 훅 (가짜 pyodbc 커넥션) ----------------------
class _FakeCursor:
    description_one = [("X", None, None, None, None, None, None)]

    def __init__(self, log):
        self.log, self._rows, self.description, self.rowcount = log, [], None, -1

    def execute(self, sql, *params):
        self.log.append(sql)
        value = "TIBERO" if sql.strip().upper() == "SELECT USER FROM DUAL" else 1
        self._rows, self.description = [(value,)], self.description_one
        return self

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self):
        pass


class _FakeOdbcConnection:
    autocommit = False

    def __init__(self, log):
        self.log, self.calls = log, []

    def cursor(self):
        return _FakeCursor(self.log)

    def setdecoding(self, sqltype, encoding=None, ctype=None):
        self.calls.append(("setdecoding", sqltype, encoding))

    def setencoding(self, encoding=None, ctype=None):
        self.calls.append(("setencoding", encoding))

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


def test_engine_initializes_without_oracle_only_queries():
    pyodbc = pytest.importorskip("pyodbc")
    register_dialects()
    cfg = DbSettings(dialect="tibero", dsn="tibero7", user="u", password="p")
    sql_log, connections = [], []

    def creator():
        connections.append(_FakeOdbcConnection(sql_log))
        return connections[-1]

    engine = create_engine(cfg.url, creator=creator, **_engine_kwargs(cfg))
    install_odbc_encoding(engine, cfg.odbc_encoding_policy)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1 FROM DUAL")).scalar() == 1

    d = engine.dialect
    assert d.server_version_info == (11, 2)
    assert d.max_identifier_length == 30
    assert d.default_schema_name == "tibero"          # SELECT USER FROM DUAL
    assert d._supports_offset_fetch is False
    assert not any(
        "V$PARAMETER" in s.upper() or "SYS_CONTEXT" in s.upper() for s in sql_log
    )
    # 새 커넥션마다 실제 pyodbc 상수로 인코딩이 적용된다
    assert connections[0].calls == [
        ("setdecoding", pyodbc.SQL_CHAR, "utf-8"),
        ("setdecoding", pyodbc.SQL_WCHAR, "utf-8"),
        ("setencoding", "utf-8"),
    ]
