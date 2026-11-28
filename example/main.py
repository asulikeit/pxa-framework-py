"""주니어 개발자 예제 — 네 패키지를 골라 쓰는 방법.

pxa-common / pxa-auth / pxa-db-connector 는 서로 의존하지 않는다.
애플리케이션이 config 를 읽어 각 패키지에 넘겨주고, 통합 어댑터를 한 줄씩
호출해 응답 포맷을 맞춘다. 주니어 개발자는 아래 '도메인 라우터'만 쓴다.

실행:
    uvicorn example.main:app --reload
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from pxa_auth import AuthSettings, UserDbSettings, build_auth_router, current_user
from pxa_auth import init_auth, shutdown_auth
from pxa_auth.integrations.pxa_common import use_pxa_common as auth_uses_common
from pxa_common import (
    ApiResponse,
    NotFoundError,
    RequestLoggingMiddleware,
    get_raw,
    register_exception_handlers,
    setup_logging,
)
from pxa_common.fastapi import APIRouter, BaseModel, Depends, FastAPI
from pxa_db_connector import DbSettings, dispose_engine, init_engine, query
from pxa_db_connector.integrations.pxa_common import use_pxa_common as db_uses_common


# ── 1) config.yaml 한 곳에서 설정을 읽어 각 패키지에 넘긴다 ──────────
def _settings():
    raw = get_raw()
    return (
        AuthSettings(**raw.get("auth", {})),
        UserDbSettings(**raw.get("user_db", {})),
        DbSettings(**raw.get("db", {})),
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()                             # config: logging.dir
    auth_cfg, user_db_cfg, db_cfg = _settings()
    init_engine(db_cfg)                         # 커넥션 풀 생성
    init_auth(auth_cfg, user_db=user_db_cfg)    # Redis 세션 + 사용자 DB
    yield
    shutdown_auth()
    dispose_engine()


app = FastAPI(lifespan=lifespan)

# ── 2) 공통기능 배선 (앱 생성 시 한 번) ─────────────────────────────
app.add_middleware(RequestLoggingMiddleware)    # request-id + 접근 로그
register_exception_handlers(app)                # 예외 -> 표준 응답
auth_uses_common(app)                           # 인증 응답/예외를 표준 포맷으로
db_uses_common(app)                             # DB 예외를 표준 포맷으로
app.include_router(build_auth_router())         # /auth/login, /logout, /me


# ── 3) 도메인 라우터 (주니어가 작성하는 부분) ───────────────────────
router = APIRouter(prefix="/items", tags=["items"])
_ITEMS: dict[int, dict] = {1: {"id": 1, "name": "사과"}}


class ItemIn(BaseModel):
    name: str


@router.get("/{item_id}", response_model=ApiResponse)
def get_item(item_id: int):
    item = _ITEMS.get(item_id)
    if item is None:
        # 없는 데이터 -> pxa-20004 (HTTP 는 200) 로 자동 변환된다
        raise NotFoundError(f"item {item_id} 없음")
    # 개발자는 결과와 메시지만 채운다
    return ApiResponse.ok(result=item, message="조회 성공")


@router.post("", response_model=ApiResponse)
def create_item(body: ItemIn, user: dict = Depends(current_user)):
    # current_user 의존성만 붙이면 인증이 강제된다 (미인증 -> pxa-20003)
    new_id = max(_ITEMS) + 1
    _ITEMS[new_id] = {"id": new_id, "name": body.name}
    return ApiResponse.ok(result=_ITEMS[new_id], message="등록 성공")


@router.get("", response_model=ApiResponse)
def search_items(keyword: str = ""):
    # 복잡한 조회는 .sql 파일로 분리한다 (세션·트랜잭션은 프레임워크가 처리)
    rows = query("example_user_search", keyword=keyword, limit=10, offset=0)
    return ApiResponse.ok(result=rows, message="검색 완료")


app.include_router(router)
