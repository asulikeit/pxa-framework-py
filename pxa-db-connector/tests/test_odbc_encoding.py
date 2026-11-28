"""ODBC 인코딩 정책 테스트 — 외부 DB 없이 검증한다."""
from types import SimpleNamespace

from sqlalchemy import create_engine

import pxa_db_connector.odbc_encoding as odbc_encoding
from pxa_db_connector import DbSettings
from pxa_db_connector.odbc_encoding import (
    OdbcEncoding,
    apply_odbc_encoding,
    install_odbc_encoding,
    is_wide_encoding,
)

FAKE_PYODBC = SimpleNamespace(SQL_CHAR=1, SQL_WCHAR=-8, SQL_WMETADATA=-99)
UTF8 = OdbcEncoding.unified("utf-8")


_UNSET = object()


class FakeConn:
    """pyodbc 처럼 ctype=None 을 거부한다(생략만 허용)."""

    def __init__(self):
        self.calls = []

    @staticmethod
    def _ctype(ctype):
        if ctype is None:
            raise TypeError("'NoneType' object cannot be interpreted as an integer")
        return None if ctype is _UNSET else ctype

    def setdecoding(self, sqltype, encoding=None, ctype=_UNSET):
        self.calls.append(("setdecoding", sqltype, encoding, self._ctype(ctype)))

    def setencoding(self, encoding=None, ctype=_UNSET):
        self.calls.append(("setencoding", encoding, self._ctype(ctype)))


# ---- 정책 계산 (DbSettings) ---------------------------------------------
def test_tibero_defaults_to_utf8_everywhere():
    cfg = DbSettings(dialect="tibero", dsn="tibero7")
    assert cfg.odbc_encoding_policy == OdbcEncoding("utf-8", "utf-8", "utf-8")


def test_existing_dialects_keep_pyodbc_defaults():
    # 하위 호환: 지정하지 않으면 기존 dialect 동작은 바뀌지 않는다
    assert DbSettings().odbc_encoding_policy is None
    assert DbSettings(dialect="mssql").odbc_encoding_policy is None


def test_explicit_encoding_applies_to_any_odbc_dialect():
    assert DbSettings(odbc_encoding="utf-8").odbc_encoding_policy == UTF8


def test_off_disables_even_tibero_default():
    cfg = DbSettings(dialect="tibero", dsn="t", odbc_encoding="off")
    assert cfg.odbc_encoding_policy is None


def test_metadata_decoding_is_opt_in():
    cfg = DbSettings(dialect="tibero", dsn="t", odbc_metadata_decoding="utf-32le")
    assert cfg.odbc_encoding_policy.metadata == "utf-32le"
    assert cfg.odbc_encoding_policy.wchar == "utf-8"
    assert DbSettings(dialect="tibero", dsn="t").odbc_encoding_policy.metadata == ""


def test_metadata_decoding_alone_on_plain_dialect():
    cfg = DbSettings(odbc_metadata_decoding="utf-16le")
    assert cfg.odbc_encoding_policy == OdbcEncoding(metadata="utf-16le")


def test_native_and_sqlite_have_no_policy():
    assert DbSettings(connector="native", odbc_encoding="utf-8").odbc_encoding_policy is None
    assert DbSettings(dialect="sqlite", odbc_encoding="utf-8").odbc_encoding_policy is None


def test_wide_encoding_leaves_sql_char_untouched():
    # UTF-16/32 로는 SQL_CHAR(바이트 문자열)를 디코딩할 수 없다
    policy = DbSettings(odbc_encoding="utf-32le").odbc_encoding_policy
    assert policy == OdbcEncoding(encoding="utf-32le", char="", wchar="utf-32le")


def test_is_wide_encoding():
    assert all(map(is_wide_encoding, ["utf-16le", "UTF16", "utf_32le", "utf-32"]))
    assert not any(map(is_wide_encoding, ["utf-8", "cp949", "latin-1"]))


# ---- pyodbc 에 적용 -----------------------------------------------------
def test_apply_calls_pyodbc_setters():
    conn = FakeConn()
    apply_odbc_encoding(conn, FAKE_PYODBC, OdbcEncoding.unified("utf-8", "utf-32le"))
    assert conn.calls == [
        ("setdecoding", 1, "utf-8", None),
        ("setdecoding", -8, "utf-8", None),
        ("setdecoding", -99, "utf-32le", None),
        ("setencoding", "utf-8", None),
    ]


def test_apply_forces_wchar_ctype_for_utf32():
    # pyodbc 는 UTF-16 만 SQL_C_WCHAR 로 추론하므로 UTF-32 는 명시해야 한다
    conn = FakeConn()
    apply_odbc_encoding(conn, FAKE_PYODBC, OdbcEncoding.unified("utf-32le"))
    assert conn.calls == [
        ("setdecoding", -8, "utf-32le", -8),
        ("setencoding", "utf-32le", -8),
    ]


def test_apply_skips_empty_fields():
    conn = FakeConn()
    apply_odbc_encoding(conn, FAKE_PYODBC, OdbcEncoding())
    assert conn.calls == []


# ---- 엔진 이벤트 배선 ---------------------------------------------------
def test_hook_runs_on_each_new_pool_connection(monkeypatch):
    seen = []
    monkeypatch.setattr(
        odbc_encoding, "apply_odbc_encoding", lambda c, m, p: seen.append(p)
    )
    engine = create_engine("sqlite://")
    install_odbc_encoding(engine, UTF8)
    with engine.connect():
        pass
    assert seen == [UTF8]


def test_no_hook_when_policy_is_empty():
    engine = create_engine("sqlite://")
    before = len(engine.pool.dispatch.connect)     # dialect 자체 리스너 포함
    install_odbc_encoding(engine, None)
    install_odbc_encoding(engine, OdbcEncoding())
    assert len(engine.pool.dispatch.connect) == before
