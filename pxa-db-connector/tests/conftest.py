"""테스트 픽스처.

외부 DB 없이 sqlite 로, 다른 pxa 패키지 없이 단독으로 검증한다.
"""
from __future__ import annotations

import pytest
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from pxa_db_connector import (
    Base,
    DbSettings,
    ValidationError,
    dispose_engine,
    init_engine,
)


class Member(Base):
    """검증 규칙을 가진 예시 모델."""

    __tablename__ = "members"
    __required__ = ("username", "email")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)

    def validate(self) -> None:
        if "@" not in self.email:
            raise ValidationError("이메일 형식이 올바르지 않습니다.")


@pytest.fixture()
def db_engine(tmp_path):
    """sqlite 엔진을 초기화하고 테스트 후 정리한다."""
    dispose_engine()
    engine = init_engine(
        DbSettings(dialect="sqlite", database=str(tmp_path / "test.db"))
    )
    Base.metadata.create_all(engine, tables=[Member.__table__])
    yield engine
    dispose_engine()
