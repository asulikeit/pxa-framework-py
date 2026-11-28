"""애플리케이션 팩토리 (요구사항 전체 통합).

주니어 개발자는 ``create_app()`` 한 번 호출로 로깅/예외/인증/DB/응답/메시지/
에이전트연계/배치 공통기능이 모두 내장된 FastAPI 앱을 얻는다.
도메인 라우터만 추가하면 된다.

사용 예::

    from pxa import create_app
    from myapp.routes import router as domain_router
    from myapp.auth import authenticate

    app = create_app(authenticator=authenticate)         # 기본
    app = create_app(authenticator=authenticate,
                     enable_agent=True, enable_batch=True)  # 연계/배치까지
    app.include_router(domain_router)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from .fastapi import FastAPI

from .auth import (
    Authenticator,
    SessionStore,
    build_auth_router,
    init_session_store,
)
from .config import Settings, get_settings
from .db.engine import dispose_engine, init_engine
from .exceptions import register_exception_handlers
from .logging_conf import setup_logging
from .messages import load_message_files
from .middleware import RequestLoggingMiddleware
from .response import ApiResponse

logger = logging.getLogger("pxa")


def create_app(
    authenticator: Optional[Authenticator] = None,
    settings: Optional[Settings] = None,
    *,
    enable_db: bool = True,
    enable_agent: bool = False,
    enable_batch: bool = False,
    session_store: Optional[SessionStore] = None,
    agent_broker=None,
) -> FastAPI:
    """공통기능이 내장된 FastAPI 앱을 생성한다.

    Args:
        authenticator: 로그인 검증 콜백. 주면 /auth 라우터가 자동 등록된다.
        settings: 설정 객체(미지정 시 config 파일/환경변수에서 로드).
        enable_db: DB 엔진/풀 초기화 여부.
        enable_agent: 에이전트 연계(/agent 라우터 + 브로커) 활성화 여부.
        enable_batch: 스토리지→RDB 자동 적재 배치 스케줄러 활성화 여부.
        session_store: 세션 저장소 주입(테스트용). 미지정 시 Redis 로 생성.
        agent_broker: AgentBroker 주입(테스트용). 미지정 시 Redis 로 생성.
    """
    cfg = settings or get_settings()

    # 1) 로깅 (요구사항 12)
    setup_logging(cfg.logging)

    # 2) 메시지 카탈로그 추가 로드 (기본 메시지는 자동 로드됨)
    if cfg.messages.files:
        load_message_files(cfg.messages.files)

    # 3) 에이전트 브로커/HTTP 클라이언트 (라우터가 참조하므로 생성 시점에 구성)
    broker = None
    if enable_agent:
        from .agent import (
            AgentBroker,
            AgentHttpClient,
            build_agent_router,
            init_agent,
        )
        broker = agent_broker or AgentBroker(cfg.redis, cfg.agent)
        http = AgentHttpClient(cfg.agent)
        init_agent(broker, http)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # DB 엔진/풀 (요구사항 9)
        if enable_db:
            init_engine(cfg.db)
        # 세션 저장소(Redis) (요구사항 1, 13)
        store = session_store or SessionStore(cfg.redis, cfg.auth)
        init_session_store(store, cfg.auth)
        # 배치 스케줄러 (스토리지 → RDB 자동 적재)
        if enable_batch:
            from .batch import init_batch
            init_batch(cfg.batch)
        logger.info("애플리케이션 시작: %s", cfg.app.name)
        yield
        if enable_batch:
            from .batch import shutdown_batch
            shutdown_batch()
        if enable_agent:
            from .agent import shutdown_agent
            shutdown_agent()
        if enable_db:
            dispose_engine()
        logger.info("애플리케이션 종료")

    app = FastAPI(title=cfg.app.name, debug=cfg.app.debug, lifespan=lifespan)

    # 공통 미들웨어 / 예외 핸들러 (요구사항 11, 12)
    app.add_middleware(RequestLoggingMiddleware)
    register_exception_handlers(app)

    # 헬스체크 (표준 응답 포맷)
    @app.get("/health", response_model=ApiResponse, tags=["system"])
    def health() -> ApiResponse:
        return ApiResponse.ok(result={"status": "UP"})

    # 인증 라우터 (요구사항 1, 4)
    if authenticator is not None:
        app.include_router(build_auth_router(authenticator))

    # 에이전트 연계 라우터 (/agent/*)
    if enable_agent:
        app.include_router(build_agent_router(broker, cfg.agent))

    return app
