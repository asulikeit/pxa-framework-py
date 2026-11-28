"""ORM CRUD 리포지토리 (요구사항 7).

단일 테이블 CRUD 는 이 리포지토리로 처리한다.
- create/update 전에 자동으로 ``is_valid()`` 검증 수행.
- 없는 데이터를 조회/변경하면 NotFoundError(pxa-20004) 발생.
복잡한 다중 테이블/집계 쿼리는 sql_loader 의 raw SQL 을 사용한다.
"""
from __future__ import annotations

from typing import Generic, Optional, Type, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..exceptions import NotFoundError
from .base import Base

M = TypeVar("M", bound=Base)


class Repository(Generic[M]):
    """제네릭 ORM 리포지토리. 모델 클래스를 주입해 사용한다."""

    def __init__(self, model: Type[M], session: Session):
        self.model = model
        self.session = session

    # ---- 조회 ----
    def get(self, pk) -> Optional[M]:
        return self.session.get(self.model, pk)

    def get_or_404(self, pk) -> M:
        """없으면 NotFoundError(pxa-20004) (요구사항 7)."""
        obj = self.get(pk)
        if obj is None:
            raise NotFoundError(
                f"{self.model.__name__}(id={pk}) 데이터를 찾을 수 없습니다."
            )
        return obj

    def list(self, limit: int = 100, offset: int = 0) -> list[M]:
        stmt = select(self.model).limit(limit).offset(offset)
        return list(self.session.scalars(stmt).all())

    # ---- 생성/수정/삭제 ----
    def create(self, obj: M) -> M:
        obj.is_valid()                 # DB 저장 전 정합성 검사 (요구사항 7)
        self.session.add(obj)
        self.session.flush()           # PK 채번
        return obj

    def update(self, pk, **fields) -> M:
        obj = self.get_or_404(pk)      # 없으면 pxa-20004
        for key, value in fields.items():
            setattr(obj, key, value)
        obj.is_valid()                 # 변경 후에도 정합성 재검증
        self.session.flush()
        return obj

    def delete(self, pk) -> None:
        obj = self.get_or_404(pk)      # 없으면 pxa-20004
        self.session.delete(obj)
        self.session.flush()
