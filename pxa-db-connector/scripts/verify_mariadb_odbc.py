"""실 DB(MariaDB) ODBC 연동 검증 스크립트.

pytest 는 외부 DB 없이 돌아야 하므로(DB 연결 테스트 제외) 실 DB 검증은
이 스크립트로 분리한다. 커넥션풀 -> 트랜잭션 -> ORM CRUD -> SQL 파일
실행까지 한 번에 확인한다.

    python scripts/verify_mariadb_odbc.py

접속정보는 환경변수로 덮어쓸 수 있다:
    PXA_VERIFY_HOST / _PORT / _USER / _PASSWORD / _DATABASE / _ODBC_DRIVER
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from sqlalchemy import Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from pxa_db_connector import (
    Base,
    DbSettings,
    NotFoundError,
    Repository,
    RequiredFieldError,
    ValidationError,
    dispose_engine,
    execute,
    init_engine,
    query,
    session_scope,
)

TABLE = "pxa_verify_member"


class Member(Base):
    """검증용 임시 테이블 모델."""

    __tablename__ = TABLE
    __required__ = ("username", "email")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)

    def validate(self) -> None:
        if "@" not in self.email:
            raise ValidationError("이메일 형식이 올바르지 않습니다.")


def build_settings(sql_dir: Path) -> DbSettings:
    env = os.environ.get
    return DbSettings(
        dialect="mariadb",
        connector="odbc",                      # 요구사항: ODBC 기본
        host=env("PXA_VERIFY_HOST", "localhost"),
        port=int(env("PXA_VERIFY_PORT", "3306")),
        user=env("PXA_VERIFY_USER", "app"),
        password=env("PXA_VERIFY_PASSWORD", "CHANGE_ME"),
        database=env("PXA_VERIFY_DATABASE", "appdb"),
        odbc_driver=env("PXA_VERIFY_ODBC_DRIVER", ""),
        odbc_params={"charset": "utf8mb4"},
        sql_dirs=[str(sql_dir)],
    )


def write_sql_files(sql_dir: Path) -> None:
    """복잡한 조회는 .sql 파일로 분리한다."""
    (sql_dir / "verify_member_search.sql").write_text(
        f"SELECT id, username, email FROM {TABLE} "
        "WHERE username LIKE CONCAT('%', :keyword, '%') ORDER BY id",
        encoding="utf-8",
    )
    (sql_dir / "verify_member_purge.sql").write_text(
        f"DELETE FROM {TABLE}", encoding="utf-8"
    )


def check(label: str, condition: bool) -> bool:
    print(f"  [{'OK ' if condition else 'FAIL'}] {label}")
    return condition


def run() -> int:
    results: list[bool] = []
    with tempfile.TemporaryDirectory() as tmp:
        sql_dir = Path(tmp)
        write_sql_files(sql_dir)
        settings = build_settings(sql_dir)

        print(f"연결: {settings.masked_url}")
        engine = init_engine(settings)
        try:
            with engine.connect() as conn:
                version = conn.execute(text("SELECT VERSION()")).scalar_one()
            results.append(check(f"ODBC 커넥션 (MariaDB {version})", True))
            results.append(check(
                "커넥션 풀 사용", type(engine.pool).__name__ == "QueuePool"
            ))

            Base.metadata.drop_all(engine, tables=[Member.__table__])
            Base.metadata.create_all(engine, tables=[Member.__table__])

            # --- ORM CRUD (단일 테이블) ---
            with session_scope() as db:
                created = Repository(Member, db).create(
                    Member(username="kimchi", email="k@x.com")
                )
                member_id = created.id
            results.append(check("ORM create + commit", member_id is not None))

            with session_scope() as db:
                found = Repository(Member, db).get_or_404(member_id)
                results.append(check("ORM 조회", found.username == "kimchi"))

            with session_scope() as db:
                Repository(Member, db).update(member_id, username="kimchi2")
            with session_scope() as db:
                updated = Repository(Member, db).get_or_404(member_id)
                results.append(check("ORM update", updated.username == "kimchi2"))

            # --- 저장 전 검증 (is_valid) ---
            try:
                with session_scope() as db:
                    Repository(Member, db).create(Member(username="no-email"))
                results.append(check("필수값 누락 시 에러", False))
            except RequiredFieldError as exc:
                results.append(check(
                    f"필수값 누락 -> {exc.code} ({exc.message})",
                    exc.code == "pxa-20002",
                ))

            try:
                with session_scope() as db:
                    Repository(Member, db).create(
                        Member(username="bad", email="not-an-email")
                    )
                results.append(check("정합성 위반 시 에러", False))
            except ValidationError as exc:
                results.append(check(
                    f"정합성 위반 -> {exc.code}", exc.code == "pxa-20001"
                ))

            # --- 없는 데이터 조회/변경 ---
            try:
                with session_scope() as db:
                    Repository(Member, db).get_or_404(9_999_999)
                results.append(check("없는 데이터 조회 시 에러", False))
            except NotFoundError as exc:
                results.append(check(
                    f"없는 데이터 -> {exc.code}", exc.code == "pxa-20004"
                ))

            # --- 예외 발생 시 rollback ---
            try:
                with session_scope() as db:
                    db.add(Member(username="rollback", email="r@x.com"))
                    db.flush()
                    raise RuntimeError("의도적 실패")
            except RuntimeError:
                pass
            rolled_back = query("verify_member_search", keyword="rollback")
            results.append(check("예외 발생 시 rollback", rolled_back == []))

            # --- SQL 파일 실행 (ORM/SQL 혼용) ---
            rows = query("verify_member_search", keyword="kim")
            results.append(check("SQL 파일 조회", len(rows) == 1))
            results.append(check(
                "SQL 파일 실행(DELETE)",
                execute("verify_member_purge") == 1,
            ))

            Base.metadata.drop_all(engine, tables=[Member.__table__])
        finally:
            dispose_engine()

    passed = sum(results)
    print(f"\n{passed}/{len(results)} 항목 통과")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(run())
