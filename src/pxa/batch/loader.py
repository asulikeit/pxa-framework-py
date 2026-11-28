"""파일 → RDB 적재기.

스토리지의 파일은 이미 RDB 에 업데이트 가능한 형태로 만들어져 있으므로
별도 검증 없이 그대로 적재한다.

지원 포맷 (확장자로 판별):
- .csv   : 헤더 = 컬럼명
- .json  : 객체 배열 [{...}, {...}]
- .jsonl : 한 줄에 JSON 객체 하나

대상 테이블은 파일명 규칙으로 정한다::

    <table>__아무이름.csv   ->  <table> 테이블
    users__20260728.csv     ->  users
    orders.jsonl            ->  orders   (구분자 없으면 파일명 전체)
"""
from __future__ import annotations

import csv
import io
import json
import logging
from pathlib import PurePosixPath

from sqlalchemy import MetaData, Table, insert
from sqlalchemy.orm import Session

logger = logging.getLogger("pxa")

_TABLE_SEP = "__"


def table_name_for(key: str) -> str:
    """스토리지 key(파일 경로)에서 대상 테이블명을 얻는다."""
    stem = PurePosixPath(key).stem          # 디렉토리/확장자 제거
    return stem.split(_TABLE_SEP, 1)[0]


def parse_file(key: str, data: bytes) -> list[dict]:
    """파일 내용을 row(dict) 리스트로 변환한다 (검증 없음)."""
    suffix = PurePosixPath(key).suffix.lower()
    text = data.decode("utf-8-sig")
    if suffix == ".csv":
        reader = csv.DictReader(io.StringIO(text))
        return [dict(row) for row in reader]
    if suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if suffix == ".json":
        parsed = json.loads(text)
        return parsed if isinstance(parsed, list) else [parsed]
    raise ValueError(f"지원하지 않는 파일 형식입니다: {key}")


def load_rows(session: Session, table_name: str, rows: list[dict]) -> int:
    """row 들을 대상 테이블에 그대로 INSERT 한다."""
    if not rows:
        return 0
    engine = session.get_bind()
    table = Table(table_name, MetaData(), autoload_with=engine)
    session.execute(insert(table), rows)
    session.flush()
    return len(rows)
