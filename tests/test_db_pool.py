"""DB 커넥션 풀(QueuePool + pyodbc) / SQL 파사드 테스트.

실제 DB 서버 없이 검증한다:
- mssql+pyodbc 연결 URL 생성 (드라이버/옵션 인코딩)
- QueuePool 풀 옵션 구성
- sqlite 파일 DB 로 query/query_one/execute 파사드 동작 (트랜잭션 포함)
"""
from __future__ import annotations

import pytest
from sqlalchemy.pool import QueuePool

from pxa.config import DbConfig
from pxa.db import engine as engine_mod
from pxa.db import execute, query, query_one
from pxa.db import sql_loader


def test_mssql_pyodbc_url():
    cfg = DbConfig(
        dialect="mssql",
        host="dbhost",
        port=1433,
        user="app",
        password="p@ss word",
        database="appdb",
        odbc_driver="ODBC Driver 17 for SQL Server",
        odbc_params={"TrustServerCertificate": "yes"},
    )
    url = cfg.url
    assert url.startswith("mssql+pyodbc://app:p%40ss+word@dbhost:1433/appdb?")
    assert "driver=ODBC+Driver+17+for+SQL+Server" in url
    assert "TrustServerCertificate=yes" in url


def test_engine_kwargs_use_queuepool():
    cfg = DbConfig(dialect="mssql", pool_size=7, max_overflow=3, pool_timeout=11)
    kwargs = engine_mod._engine_kwargs(cfg)
    assert kwargs["poolclass"] is QueuePool
    assert kwargs["pool_size"] == 7
    assert kwargs["max_overflow"] == 3
    assert kwargs["pool_timeout"] == 11
    assert kwargs["pool_pre_ping"] is True
    assert kwargs["fast_executemany"] is True   # pyodbc 최적화


def test_engine_kwargs_sqlite_skips_pool_options():
    kwargs = engine_mod._engine_kwargs(DbConfig(dialect="sqlite", database=":memory:"))
    assert "poolclass" not in kwargs
    assert "pool_size" not in kwargs


@pytest.fixture()
def sqlite_db(tmp_path):
    """임시 sqlite DB + SQL 디렉토리를 등록한 엔진."""
    sql_dir = tmp_path / "sql"
    sql_dir.mkdir()
    (sql_dir / "create_items.sql").write_text(
        "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
        encoding="utf-8",
    )
    (sql_dir / "insert_item.sql").write_text(
        "INSERT INTO items (id, name) VALUES (:id, :name)", encoding="utf-8"
    )
    (sql_dir / "select_items.sql").write_text(
        "SELECT id, name FROM items ORDER BY id", encoding="utf-8"
    )
    cfg = DbConfig(
        dialect="sqlite",
        database=(tmp_path / "test.db").as_posix(),
        sql_dirs=[str(sql_dir)],
    )
    engine_mod.dispose_engine()
    engine_mod.init_engine(cfg)
    yield cfg
    engine_mod.dispose_engine()
    sql_loader._registered_dirs.clear()   # 테스트 간 전역 등록 격리


def test_sql_facade_query_and_execute(sqlite_db):
    execute("create_items")
    assert execute("insert_item", id=1, name="사과") == 1
    assert execute("insert_item", id=2, name="배") == 1

    rows = query("select_items")
    assert rows == [{"id": 1, "name": "사과"}, {"id": 2, "name": "배"}]
    assert query_one("select_items") == {"id": 1, "name": "사과"}


def test_sql_facade_rollback_on_error(sqlite_db):
    execute("create_items")
    execute("insert_item", id=1, name="사과")
    # PK 중복 -> 예외 발생, 트랜잭션은 자동 rollback 되고 예외가 전파된다.
    with pytest.raises(Exception):
        execute("insert_item", id=1, name="중복")
    assert len(query("select_items")) == 1
