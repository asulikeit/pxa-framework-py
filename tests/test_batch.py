"""배치(스토리지 → RDB 자동 적재) 테스트.

sqlite + 로컬 디렉토리 스토리지로 실제 적재 흐름 전체를 검증한다
(외부 스토리지/DB 불필요).
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from pxa.batch import StorageSyncJob
from pxa.config import BatchConfig, BatchStorageConfig, DbConfig
from pxa.db.engine import dispose_engine, init_engine, session_scope


@pytest.fixture()
def batch_env(tmp_path):
    """sqlite DB + inbox 디렉토리 + 대상 테이블(products)을 준비한다."""
    dispose_engine()
    engine = init_engine(
        DbConfig(dialect="sqlite", database=str(tmp_path / "test.db"))
    )
    with engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE products (id INTEGER, name TEXT, price INTEGER)")
        )
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    cfg = BatchConfig(
        enabled=True,
        poll_interval=1,
        storage=BatchStorageConfig(type="local", dir=str(inbox)),
    )
    job = StorageSyncJob(cfg)
    job.ensure_log_table()
    yield inbox, job
    dispose_engine()


def _count(table: str) -> int:
    with session_scope() as db:
        return db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()


def test_csv_file_loaded_to_table(batch_env):
    inbox, job = batch_env
    (inbox / "products__20260728.csv").write_text(
        "id,name,price\n1,사과,1000\n2,배,2000\n", encoding="utf-8"
    )
    assert job.run_once() == 1          # 신규 파일 1건 적재
    assert _count("products") == 2
    assert job.run_once() == 0          # 재실행 시 중복 적재 없음
    assert _count("products") == 2


def test_new_file_detected_and_appended(batch_env):
    inbox, job = batch_env
    (inbox / "products__a.csv").write_text(
        "id,name,price\n1,사과,1000\n", encoding="utf-8"
    )
    job.run_once()
    lines = [
        json.dumps({"id": 2, "name": "배", "price": 2000}),
        json.dumps({"id": 3, "name": "감", "price": 3000}),
    ]
    (inbox / "products__b.jsonl").write_text("\n".join(lines), encoding="utf-8")
    assert job.run_once() == 1          # 신규 파일만 적재
    assert _count("products") == 3


def test_failed_file_logged_and_others_continue(batch_env):
    inbox, job = batch_env
    (inbox / "no_such_table__1.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (inbox / "products__ok.json").write_text(
        json.dumps([{"id": 1, "name": "사과", "price": 1000}]), encoding="utf-8"
    )
    assert job.run_once() == 1          # 실패 파일과 무관하게 정상 파일은 적재
    assert _count("products") == 1
    with session_scope() as db:
        failed = db.execute(
            text("SELECT status FROM pxa_batch_file_log WHERE file_key LIKE 'no_such%'")
        ).scalar_one()
    assert failed == "failed"
