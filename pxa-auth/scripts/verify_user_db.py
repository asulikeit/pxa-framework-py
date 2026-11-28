"""사용자 DB 추상화 검증 스크립트 (실 DB 사용).

기본 DB 는 PostgreSQL 이지만 ``UserDbSettings.dialect`` 만 바꾸면 DB 가
교체된다는 것을, 제공된 MariaDB 로 확인한다. connector 를 native/odbc 로
바꿔가며 같은 코드가 그대로 도는지도 함께 본다.

    python scripts/verify_user_db.py

접속정보는 환경변수로 덮어쓸 수 있다:
    PXA_VERIFY_HOST / _PORT / _USER / _PASSWORD / _DATABASE
"""
from __future__ import annotations

import os
import sys

from sqlalchemy import create_engine, text

from pxa_auth import SqlUserStore, UserDbSettings, hash_password, make_authenticator

TABLE = "pxa_verify_user"
LOGIN_PASSWORD = "s3cret!"


def build_settings(connector: str) -> UserDbSettings:
    env = os.environ.get
    return UserDbSettings(
        dialect="mariadb",                 # 기본 postgresql 에서 교체
        connector=connector,
        host=env("PXA_VERIFY_HOST", "localhost"),
        port=int(env("PXA_VERIFY_PORT", "3306")),
        user=env("PXA_VERIFY_USER", "app"),
        password=env("PXA_VERIFY_PASSWORD", "CHANGE_ME"),
        database=env("PXA_VERIFY_DATABASE", "appdb"),
        table=TABLE,
        session_columns=("id", "username", "roles"),
    )


def prepare_table(settings: UserDbSettings) -> None:
    engine = create_engine(settings.url)
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLE}"))
        conn.execute(text(
            f"CREATE TABLE {TABLE} ("
            " id INT PRIMARY KEY,"
            " username VARCHAR(50) NOT NULL UNIQUE,"
            " roles VARCHAR(100),"
            " password_hash VARCHAR(255) NOT NULL,"
            " is_active TINYINT(1) NOT NULL DEFAULT 1)"
        ))
        conn.execute(
            text(
                f"INSERT INTO {TABLE} VALUES"
                " (1,'alice','user',:h,1), (2,'bob','user',:h,0)"
            ),
            {"h": hash_password(LOGIN_PASSWORD)},
        )
    engine.dispose()


def drop_table(settings: UserDbSettings) -> None:
    engine = create_engine(settings.url)
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLE}"))
    engine.dispose()


def check(label: str, condition: bool) -> bool:
    print(f"  [{'OK ' if condition else 'FAIL'}] {label}")
    return condition


def verify(connector: str) -> list[bool]:
    settings = build_settings(connector)
    print(f"\n[connector={connector}] {settings.masked_url}")
    prepare_table(settings)
    store = SqlUserStore(settings)
    authenticate = make_authenticator(store, settings)
    try:
        results = [
            check("사용자 조회", store.find_by_username("alice") is not None),
            check("없는 사용자 -> None",
                  store.find_by_username("ghost") is None),
            check("SQL 인젝션 시도 무력화",
                  store.find_by_username("alice' OR '1'='1") is None),
        ]
        session = authenticate("alice", LOGIN_PASSWORD)
        results.append(check(f"로그인 성공 -> {session}", session is not None))
        results.append(check(
            "비밀번호 해시가 세션에 없음",
            session is not None and "password_hash" not in session,
        ))
        results.append(check(
            "틀린 비밀번호 거부",
            authenticate("alice", "wrong") is None,
        ))
        results.append(check(
            "비활성 계정 거부", authenticate("bob", LOGIN_PASSWORD) is None
        ))
        return results
    finally:
        store.close()
        drop_table(settings)


def run() -> int:
    print(f"기본 dialect: {UserDbSettings().dialect} "
          f"-> mariadb 로 교체해 검증한다")
    results: list[bool] = []
    for connector in ("native", "odbc"):
        results.extend(verify(connector))

    passed = sum(results)
    print(f"\n{passed}/{len(results)} 항목 통과")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(run())
