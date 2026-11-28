"""사용자 모델 (요구사항 2).

사용자 정보는 DB(PostgreSQL 기본)에 저장된다.
필수값/정합성 검증 예시를 포함한다.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base
from ..exceptions import ValidationError


class User(Base):
    __tablename__ = "users"
    __required__ = ("username", "email", "password_hash")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def validate(self) -> None:
        # 정합성 규칙 예시: 이메일 형식, 사용자명 길이
        if "@" not in self.email:
            raise ValidationError("이메일 형식이 올바르지 않습니다.")
        if len(self.username) < 3:
            raise ValidationError("사용자명은 3자 이상이어야 합니다.")
