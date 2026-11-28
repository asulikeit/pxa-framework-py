"""스토리지 → RDB 동기화 배치 잡.

주기적으로 오브젝트 스토리지를 확인해 신규 파일(미처리 key/etag)을
대상 테이블에 적재하고 이력을 남긴다. 파일 단위 트랜잭션이며,
한 파일이 실패해도 다른 파일 처리는 계속된다.
"""
from __future__ import annotations

import logging

from ..config import BatchConfig
from ..db.engine import get_engine, session_scope
from .loader import load_rows, parse_file, table_name_for
from .storage import ObjectStorage, build_storage
from .tracker import BatchFileLog, ProcessedTracker

logger = logging.getLogger("pxa")


class StorageSyncJob:
    """오브젝트 스토리지 폴링 → 신규 파일 RDB 적재 잡."""

    def __init__(self, cfg: BatchConfig, storage: ObjectStorage | None = None):
        self._cfg = cfg
        self._storage = storage or build_storage(cfg.storage)

    def ensure_log_table(self) -> None:
        """처리 이력 테이블(pxa_batch_file_log)을 없으면 생성한다."""
        BatchFileLog.metadata.create_all(
            get_engine(), tables=[BatchFileLog.__table__]
        )

    def run_once(self) -> int:
        """1회 폴링. 적재한 파일 수를 반환한다 (스케줄러가 주기 호출)."""
        objects = self._storage.list()
        loaded = 0
        for obj in objects:
            with session_scope() as session:
                tracker = ProcessedTracker(session)
                if tracker.is_processed(obj.key, obj.etag):
                    continue
            if self._process(obj.key, obj.etag):
                loaded += 1
        return loaded

    def _process(self, key: str, etag: str) -> bool:
        table = table_name_for(key)
        try:
            rows = parse_file(key, self._storage.read(key))
            # 파일 단위 트랜잭션: 적재 + 이력 기록이 함께 commit/rollback 된다.
            with session_scope() as session:
                count = load_rows(session, table, rows)
                ProcessedTracker(session).mark(
                    key, etag, status="done", table=table, rows=count
                )
            logger.info("배치 적재 완료: %s -> %s (%d행)", key, table, count)
            return True
        except Exception as exc:
            logger.exception("배치 적재 실패: %s", key)
            try:
                with session_scope() as session:
                    ProcessedTracker(session).mark(
                        key, etag, status="failed", table=table, error=str(exc)
                    )
            except Exception:  # 이력 기록 실패는 다음 주기에 재시도
                logger.exception("배치 실패 이력 기록 실패: %s", key)
            return False
