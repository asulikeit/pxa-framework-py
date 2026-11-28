"""배치 패키지 공개 API.

주니어 개발자는 배치를 **전혀 고려하지 않아도 된다.**
config(batch.enabled=true) 만 켜면 프레임워크가 오브젝트 스토리지를
주기적으로 확인해 신규 파일을 RDB 에 자동 적재한다.

- 신규 파일 판별: 처리 이력(pxa_batch_file_log)의 key/etag 비교
- 대상 테이블: 파일명 규칙 ``<table>__아무이름.csv`` (csv/json/jsonl)
- 파일은 적재 가능한 형태로 제공되므로 검증 없이 그대로 INSERT 한다

필요 시 커스텀 주기 잡을 추가할 수 있다 (선택)::

    from pxa.batch import schedule_job

    schedule_job("정산", interval=3600, func=run_settlement)
"""
from __future__ import annotations

import logging
from typing import Callable, Optional

from ..config import BatchConfig
from .job import StorageSyncJob
from .loader import load_rows, parse_file, table_name_for
from .scheduler import IntervalScheduler
from .storage import (
    LocalDirStorage,
    ObjectStorage,
    S3Storage,
    StorageObject,
    build_storage,
)
from .tracker import BatchFileLog, ProcessedTracker

logger = logging.getLogger("pxa")

_scheduler: Optional[IntervalScheduler] = None
_sync_job: Optional[StorageSyncJob] = None

# 앱 시작 전에 등록된 커스텀 잡 보관 (agent 와 동일한 패턴)
_pending_jobs: list[tuple[str, float, Callable[[], object]]] = []


def init_batch(
    cfg: BatchConfig, storage: Optional[ObjectStorage] = None
) -> IntervalScheduler:
    """create_app 시점에 배치 스케줄러를 구성/시작한다(내부용)."""
    global _scheduler, _sync_job
    _scheduler = IntervalScheduler()
    _sync_job = StorageSyncJob(cfg, storage=storage)
    _sync_job.ensure_log_table()
    _scheduler.add_job(
        "storage-sync", cfg.poll_interval, _sync_job.run_once
    )
    for name, interval, func in _pending_jobs:
        _scheduler.add_job(name, interval, func)
    _pending_jobs.clear()
    _scheduler.start()
    logger.info("배치 시작: poll_interval=%ss", cfg.poll_interval)
    return _scheduler


def shutdown_batch() -> None:
    """앱 종료 시 스케줄러를 정리한다(내부용)."""
    global _scheduler, _sync_job
    if _scheduler is not None:
        _scheduler.stop()
    _scheduler = None
    _sync_job = None


def schedule_job(
    name: str, interval: float, func: Callable[[], object]
) -> None:
    """커스텀 주기 잡을 등록한다 (선택 기능).

    앱 시작 전에 호출하면 시작 시점에 자동 적용된다.
    """
    if _scheduler is None:
        _pending_jobs.append((name, interval, func))
        return
    _scheduler.add_job(name, interval, func)


def run_sync_once() -> int:
    """스토리지 동기화를 즉시 1회 실행한다 (운영 수동 실행/테스트용)."""
    if _sync_job is None:
        raise RuntimeError(
            "배치가 초기화되지 않았습니다. "
            "config 의 batch.enabled 를 확인하세요."
        )
    return _sync_job.run_once()


__all__ = [
    "init_batch",
    "shutdown_batch",
    "schedule_job",
    "run_sync_once",
    "StorageSyncJob",
    "IntervalScheduler",
    "ObjectStorage",
    "StorageObject",
    "LocalDirStorage",
    "S3Storage",
    "build_storage",
    "BatchFileLog",
    "ProcessedTracker",
    "parse_file",
    "load_rows",
    "table_name_for",
]
