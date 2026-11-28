"""오브젝트 스토리지 추상화 (배치).

배치는 오브젝트 스토리지를 주기적으로 확인해 신규 파일을 가져온다.
스토리지 종류는 config(batch.storage.type)로만 결정되며, 주니어 개발자는
이 모듈을 직접 다루지 않는다.

- local : 로컬/NAS 디렉토리 (개발·테스트용)
- s3    : S3 호환 스토리지 (AWS S3, MinIO 등, ``pip install "pxa-framework-be[s3]"``)
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..config import BatchStorageConfig

logger = logging.getLogger("pxa")


@dataclass
class StorageObject:
    """스토리지 파일 메타데이터. etag 변경 = 다른 파일로 간주."""

    key: str          # 파일 식별자 (prefix 이하 경로)
    etag: str         # 변경 감지용 (mtime/size 또는 S3 ETag)
    size: int


class ObjectStorage(Protocol):
    """스토리지 구현 프로토콜."""

    def list(self) -> list[StorageObject]:
        """대상 파일 목록을 반환한다."""
        ...

    def read(self, key: str) -> bytes:
        """파일 내용을 읽는다."""
        ...


class LocalDirStorage:
    """로컬 디렉토리 스토리지 (개발/테스트, NAS 마운트 등)."""

    def __init__(self, cfg: BatchStorageConfig):
        self._dir = Path(cfg.dir)
        self._prefix = cfg.prefix or ""

    def list(self) -> list[StorageObject]:
        base = self._dir
        if not base.is_dir():
            return []
        objects: list[StorageObject] = []
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            key = path.relative_to(base).as_posix()
            if self._prefix and not key.startswith(self._prefix):
                continue
            stat = path.stat()
            objects.append(
                StorageObject(
                    key=key,
                    etag=f"{stat.st_mtime_ns}:{stat.st_size}",
                    size=stat.st_size,
                )
            )
        return objects

    def read(self, key: str) -> bytes:
        return (self._dir / key).read_bytes()


class S3Storage:
    """S3 호환 스토리지 (AWS S3 / MinIO). boto3 는 선택 의존성."""

    def __init__(self, cfg: BatchStorageConfig):
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "S3 스토리지를 사용하려면 boto3 가 필요합니다: "
                'pip install "pxa-framework-be[s3]"'
            ) from exc
        self._bucket = cfg.bucket
        self._prefix = cfg.prefix or ""
        self._client = boto3.client(
            "s3",
            endpoint_url=cfg.endpoint,       # MinIO 등 호환 스토리지
            aws_access_key_id=cfg.access_key,
            aws_secret_access_key=cfg.secret_key,
            region_name=cfg.region,
        )

    def list(self) -> list[StorageObject]:
        objects: list[StorageObject] = []
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self._bucket, Prefix=self._prefix):
            for item in page.get("Contents", []):
                if item["Key"].endswith("/"):
                    continue
                objects.append(
                    StorageObject(
                        key=item["Key"],
                        etag=item["ETag"].strip('"'),
                        size=item["Size"],
                    )
                )
        return objects

    def read(self, key: str) -> bytes:
        response = self._client.get_object(Bucket=self._bucket, Key=key)
        return response["Body"].read()


def build_storage(cfg: BatchStorageConfig) -> ObjectStorage:
    """config 에 따라 스토리지 구현을 생성한다."""
    if cfg.type == "local":
        return LocalDirStorage(cfg)
    if cfg.type == "s3":
        return S3Storage(cfg)
    raise ValueError(f"지원하지 않는 batch.storage.type: {cfg.type}")
