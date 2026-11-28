"""요청/응답 로깅 미들웨어 (요구사항 11, 12).

모든 요청에 request-id 를 부여하고 처리시간과 함께 로깅한다.
주니어 개발자는 별도 설정 없이 자동으로 접근 로그를 얻는다.
"""
from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("pxa")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            elapsed = (time.perf_counter() - start) * 1000
            logger.exception(
                "[%s] %s %s -> EXC (%.1fms)",
                request_id, request.method, request.url.path, elapsed,
            )
            raise
        elapsed = (time.perf_counter() - start) * 1000
        logger.info(
            "[%s] %s %s -> %s (%.1fms)",
            request_id, request.method, request.url.path,
            response.status_code, elapsed,
        )
        response.headers["X-Request-Id"] = request_id
        return response
