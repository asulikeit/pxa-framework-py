"""ORM 베이스 모델 + 저장 전 검증.

- 모든 ORM 모델은 ``Base`` 를 상속한다.
- DB 작업 전에 ``is_valid()`` 로 정합성을 검증한다.
- 필수 컬럼(``__required__``) 누락 시 RequiredFieldError(pxa-20002).
- 추가 규칙은 모델별 ``validate()`` 오버라이드로 정의한다.
"""
from __future__ import annotations

from typing import Iterable

from sqlalchemy.orm import DeclarativeBase

from .errors import RequiredFieldError


class Base(DeclarativeBase):
    """공통 ORM 베이스.

    하위 모델은 ``__required__`` 로 필수 컬럼명을 선언한다::

        class User(Base):
            __tablename__ = "users"
            __required__ = ("username", "email")
    """

    __required__: tuple[str, ...] = ()

    def _missing_required(self) -> list[str]:
        missing = []
        for field in self.__required__:
            value = getattr(self, field, None)
            if value is None or (isinstance(value, str) and value.strip() == ""):
                missing.append(field)
        return missing

    def validate(self) -> None:
        """모델별 추가 정합성 규칙. 하위 클래스에서 오버라이드한다.

        규칙 위반 시 ``ValidationError`` 를 raise 한다.
        """
        return None

    def is_valid(self) -> bool:
        """DB 작업 전 검증 진입점.

        필수값 누락 -> RequiredFieldError, 정합성 위반 -> ValidationError.
        통과하면 True 를 반환한다.
        """
        missing = self._missing_required()
        if missing:
            raise RequiredFieldError(missing)
        self.validate()
        return True

    def to_dict(self, exclude: Iterable[str] = ()) -> dict:
        excluded = set(exclude)
        return {
            c.name: getattr(self, c.name)
            for c in self.__table__.columns
            if c.name not in excluded
        }
