"""배치 스케줄러 (interval 기반, 백그라운드 스레드).

등록된 잡을 지정 주기로 실행한다. 잡 예외는 로깅 후 다음 주기에
계속 실행되며, 앱 종료 시 스레드가 정리된다.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

logger = logging.getLogger("pxa")


@dataclass
class _Job:
    name: str
    interval: float
    func: Callable[[], object]
    next_run: float = field(default=0.0)


class IntervalScheduler:
    """단순 interval 스케줄러."""

    def __init__(self, tick: float = 1.0):
        self._tick = tick
        self._jobs: list[_Job] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def add_job(
        self, name: str, interval: float, func: Callable[[], object]
    ) -> None:
        self._jobs.append(_Job(name=name, interval=interval, func=func))
        logger.info("배치 잡 등록: %s (interval=%ss)", name, interval)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._loop, name="pxa-batch-scheduler", daemon=True
        )
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            now = time.monotonic()
            for job in self._jobs:
                if now < job.next_run:
                    continue
                job.next_run = now + job.interval
                try:
                    job.func()
                except Exception:
                    logger.exception("배치 잡 오류: %s", job.name)
            self._stop.wait(self._tick)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
