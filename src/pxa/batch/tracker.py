"""배치 처리 이력 관리 (신규 파일 판별).

처리한 파일의 key/etag 를 RDB 테이블(pxa_batch_file_log)에 기록한다.
같은 key 라도 etag(내용) 가 바뀌면 신규 파일로 간주해 다시 적재한다.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from ..db.base import Base


class BatchFileLog(Base):
    """배치가 처리한 스토리지 파일 이력."""

    __tablename__ = "pxa_batch_file_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    file_key: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    etag: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # done|failed
    target_table: Mapped[str] = mapped_column(String(200), nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(1000), nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProcessedTracker:
    """처리 이력 조회/기록."""

    def __init__(self, session: Session):
        self._session = session

    def is_processed(self, key: str, etag: str) -> bool:
        stmt = (
            select(BatchFileLog.id)
            .where(
                BatchFileLog.file_key == key,
                BatchFileLog.etag == etag,
                BatchFileLog.status == "done",
            )
            .limit(1)
        )
        return self._session.execute(stmt).first() is not None

    def mark(
        self,
        key: str,
        etag: str,
        *,
        status: str,
        table: str | None = None,
        rows: int = 0,
        error: str | None = None,
    ) -> None:
        self._session.add(
            BatchFileLog(
                file_key=key,
                etag=etag,
                status=status,
                target_table=table,
                row_count=rows,
                error=(error or "")[:1000] or None,
                processed_at=datetime.now(timezone.utc),
            )
        )
        self._session.flush()
