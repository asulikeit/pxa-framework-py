"""환경설정 로딩 모듈 (요구사항 10).

YAML config 파일 + 환경변수에서 설정을 읽어 타입이 보장된 객체로 제공한다.
접속정보/경로 등 어떤 환경값도 코드에 하드코딩하지 않는다.

우선순위: 환경변수(PXA_*) > config.yaml > 기본값
config 파일 경로는 환경변수 ``PXA_CONFIG`` 로 지정한다.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus, urlencode

import yaml
from .fastapi import BaseModel, Field

DEFAULT_CONFIG_PATH = "config/config.yaml"


class AppConfig(BaseModel):
    name: str = "pxa-app"
    debug: bool = False


class LoggingConfig(BaseModel):
    dir: str = "./logs"
    level: str = "INFO"
    filename: str = "app.log"
    rotate_when: str = "midnight"
    backup_count: int = 14


class DbConfig(BaseModel):
    dialect: str = "postgresql"  # postgresql | mariadb | mysql | mssql | sqlite
    host: str = "localhost"
    port: int = 5432             # mssql 은 보통 1433
    user: str = "app"
    password: str = "changeme"
    database: str = "appdb"
    pool_size: int = 10
    max_overflow: int = 5
    pool_timeout: int = 30
    pool_recycle: int = 1800
    echo: bool = False
    # --- mssql(pyodbc) 전용: ODBC 드라이버/접속 옵션 ---
    odbc_driver: str = "ODBC Driver 17 for SQL Server"
    odbc_params: dict[str, str] = Field(default_factory=dict)
    # 애플리케이션 .sql 디렉토리 목록 — pxa.db.query()/execute() 가 파일명을 검색
    sql_dirs: list[str] = Field(default_factory=list)

    @property
    def is_sqlite(self) -> bool:
        return self.dialect == "sqlite"

    @property
    def url(self) -> str:
        """SQLAlchemy 연결 URL 을 dialect 에 맞게 생성한다 (DB 추상화)."""
        if self.dialect == "sqlite":
            # database 는 파일 경로. 절대경로면 sqlite:////abs, 상대면 sqlite:///rel
            return f"sqlite:///{self.database}"
        user = quote_plus(self.user)
        password = quote_plus(self.password)
        if self.dialect == "mssql":
            # pyodbc 는 ODBC 드라이버명을 query string 으로 받는다.
            params = {"driver": self.odbc_driver, **self.odbc_params}
            qs = urlencode(params, quote_via=quote_plus)
            return (
                f"mssql+pyodbc://{user}:{password}"
                f"@{self.host}:{self.port}/{self.database}?{qs}"
            )
        drivers = {
            "postgresql": "postgresql+psycopg",
            "mariadb": "mariadb+pymysql",
            "mysql": "mysql+pymysql",
        }
        driver = drivers.get(self.dialect)
        if driver is None:
            raise ValueError(f"지원하지 않는 db.dialect: {self.dialect}")
        return (
            f"{driver}://{user}:{password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


class RedisConfig(BaseModel):
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: Optional[str] = None


class AuthConfig(BaseModel):
    cookie_name: str = "PXA_SESSION"
    cookie_secure: bool = True
    cookie_samesite: str = "lax"
    cookie_domain: Optional[str] = None
    session_ttl_seconds: int = 3600
    token_bytes: int = 32


class AgentConfig(BaseModel):
    """에이전트 연계 설정 (Redis pub/sub · 작업큐 · REST 호출)."""

    namespace: str = "pxa"                 # Redis key 네임스페이스
    request_timeout: float = 5.0           # 동기 request 기본 타임아웃(초)
    http_timeout: float = 10.0             # agent_call HTTP 타임아웃(초)
    events_auth: bool = True               # /agent 라우터 인증 적용 여부
    # 이름 -> base URL (agent_call 대상). 예: {"credit-agent": "http://..."}
    endpoints: dict[str, str] = Field(default_factory=dict)


class BatchStorageConfig(BaseModel):
    """배치가 폴링할 오브젝트 스토리지 설정."""

    type: str = "local"                    # local | s3
    dir: str = "./batch_inbox"             # local 디렉토리
    prefix: Optional[str] = None           # 대상 prefix(폴더/키 접두)
    # --- s3 계열 ---
    bucket: Optional[str] = None
    endpoint: Optional[str] = None         # MinIO 등 호환 스토리지
    access_key: Optional[str] = None
    secret_key: Optional[str] = None
    region: Optional[str] = None


class BatchConfig(BaseModel):
    """배치(스토리지 → RDB 자동 적재) 설정."""

    enabled: bool = False                  # true 면 앱 시작 시 스케줄러 가동
    poll_interval: float = 60.0            # 폴링 주기(초)
    storage: BatchStorageConfig = Field(default_factory=BatchStorageConfig)


class MessagesConfig(BaseModel):
    """메시지 카탈로그 설정. 애플리케이션 자체 YAML 을 추가 로드한다."""

    files: list[str] = Field(default_factory=list)


class Settings(BaseModel):
    app: AppConfig = Field(default_factory=AppConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    db: DbConfig = Field(default_factory=DbConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    batch: BatchConfig = Field(default_factory=BatchConfig)
    messages: MessagesConfig = Field(default_factory=MessagesConfig)


def _apply_env_overrides(data: dict) -> dict:
    """PXA_SECTION__KEY 형태의 환경변수로 설정을 덮어쓴다.

    예) PXA_DB__HOST=db.internal  ->  data['db']['host'] = 'db.internal'
    """
    prefix = "PXA_"
    for env_key, env_val in os.environ.items():
        if not env_key.startswith(prefix) or env_key == "PXA_CONFIG":
            continue
        path = env_key[len(prefix):].lower().split("__")
        cursor = data
        for part in path[:-1]:
            cursor = cursor.setdefault(part, {})
        cursor[path[-1]] = env_val
    return data


def load_settings(config_path: Optional[str] = None) -> Settings:
    """config 파일과 환경변수를 읽어 Settings 를 생성한다."""
    path = config_path or os.environ.get("PXA_CONFIG", DEFAULT_CONFIG_PATH)
    raw: dict = {}
    cfg_file = Path(path)
    if cfg_file.is_file():
        raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    raw = _apply_env_overrides(raw)
    return Settings(**raw)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """프로세스 전역에서 한 번만 로드되는 설정 싱글톤."""
    return load_settings()
