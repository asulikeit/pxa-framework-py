"""Tibero 4바이트 문자(이모지) 왕복 검증 — 어느 계층에서 깨지는지 가려낸다.

pytest 는 외부 DB 없이 돌아야 하므로 실 DB 검증은 이 스크립트로 분리한다.

1) 매트릭스(기본): pxa-db-connector / SQLAlchemy 없이 **순수 pyodbc** 로
   클라이언트 인코딩 x 컬럼 타입 x 샘플 문자열을 돌려 드라이버·서버 문제를
   라이브러리 문제와 분리한다. 판정 기준은 클라이언트 디코딩이 아니라
   **서버가 저장한 바이트(DUMP)** 이다.
2) --e2e: 매트릭스로 확정한 인코딩으로 pxa-db-connector 경로를 확인한다.

    export PXA_VERIFY_DSN=tibero7 PXA_VERIFY_USER=tibero PXA_VERIFY_PASSWORD=tmax
    python scripts/verify_tibero_emoji.py
    python scripts/verify_tibero_emoji.py --e2e utf-8 --column "NVARCHAR2(100)"

TBCLI_WCHAR_TYPE 를 바꿔 가며(미설정 / ucs2) 실행해 결과를 비교한다.
"""
from __future__ import annotations

import argparse
import os
import sys

import pyodbc

TABLE = "PXA_EMOJI_PROBE"
SAMPLES = {
    "BMP 한글": "가나다",
    "이모지 U+1F600": "\U0001F600",
    "혼합": "한글\U0001F600abc",
    "CJK확장B U+20BB7": "\U00020BB7",
}


def _utf8(c):
    c.setdecoding(pyodbc.SQL_CHAR, encoding="utf-8")
    c.setdecoding(pyodbc.SQL_WCHAR, encoding="utf-8")
    c.setencoding(encoding="utf-8")


def _utf8_meta32(c):
    _utf8(c)
    c.setdecoding(pyodbc.SQL_WMETADATA, encoding="utf-32le")


def _wchar32(c):
    c.setdecoding(pyodbc.SQL_WCHAR, encoding="utf-32le", ctype=pyodbc.SQL_WCHAR)
    c.setencoding(encoding="utf-32le", ctype=pyodbc.SQL_WCHAR)


# 클라이언트 인코딩 후보 — DbSettings(odbc_encoding=...) 값과 대응한다
COMBOS = {
    "A pyodbc기본(off)": lambda c: None,
    "B utf-8": _utf8,
    "C utf-8+meta32": _utf8_meta32,
    "D utf-32le": _wchar32,
}

# 컬럼 타입 후보 — 앞에서부터 시도해서 되는 첫 번째 DDL 을 쓴다
COLUMN_TYPES = {
    "VARCHAR": ["VARCHAR2(100 CHAR)", "VARCHAR2(400)"],
    "NVARCHAR": ["NVARCHAR2(100)", "NVARCHAR(100)", "NCHAR VARYING(100)"],
    "CLOB": ["CLOB"],
}


def env(name: str, default: str = "") -> str:
    return os.environ.get(f"PXA_VERIFY_{name}", default)


def connect():
    return pyodbc.connect(
        f"DSN={env('DSN')};UID={env('USER')};PWD={env('PASSWORD')}"
    )


def first_line(exc: Exception) -> str:
    return str(exc).splitlines()[0][:70]


def fetch_scalar(cur, sql: str, *params):
    try:
        row = cur.execute(sql, *params).fetchone()
        return row[0] if row else None
    except pyodbc.Error as exc:
        return f"n/a ({first_line(exc)})"


def drop_table(cn, name: str) -> None:
    try:
        cn.cursor().execute(f"DROP TABLE {name}")
        cn.commit()
    except pyodbc.Error:
        cn.rollback()


def print_environment() -> None:
    print(f"pyodbc {pyodbc.version}  drivers={pyodbc.drivers()}")
    for name in ("TBCLI_WCHAR_TYPE", "TB_NLS_LANG", "LANG", "ODBCINI", "ODBCSYSINI"):
        print(f"  {name}={os.environ.get(name)!r}")
    cn = connect()
    cur = cn.cursor()
    for name in ("NLS_CHARACTERSET", "NLS_NCHAR_CHARACTERSET"):
        value = fetch_scalar(cur, "SELECT value FROM _dd_props WHERE name = ?", name)
        print(f"  {name}={value}")
    cn.close()


def create_probe_table(cn) -> dict:
    """컬럼 타입별로 되는 DDL 을 찾아 검증 테이블을 만든다."""
    cur = cn.cursor()
    drop_table(cn, TABLE)
    chosen = {}
    for label, candidates in COLUMN_TYPES.items():
        for ddl in candidates:
            try:
                cur.execute(f"CREATE TABLE PXA_TYPE_PROBE (c {ddl})")
                cn.commit()
                drop_table(cn, "PXA_TYPE_PROBE")
                chosen[label] = ddl
                break
            except pyodbc.Error:
                cn.rollback()
    if chosen:
        cols = ", ".join(f"c_{label.lower()} {ddl}" for label, ddl in chosen.items())
        cur.execute(f"CREATE TABLE {TABLE} (id NUMBER, {cols})")
        cn.commit()
    return chosen


def probe(combo: str, apply, chosen: dict) -> list[tuple]:
    rows = []
    cn = connect()
    try:
        apply(cn)
        cur = cn.cursor()
        for label in chosen:
            col = f"c_{label.lower()}"
            for sample_name, sample in SAMPLES.items():
                try:
                    cur.execute(f"DELETE FROM {TABLE}")
                    cur.execute(f"INSERT INTO {TABLE} (id, {col}) VALUES (1, ?)", sample)
                    cn.commit()
                except pyodbc.Error as exc:
                    cn.rollback()
                    rows.append((combo, label, sample_name, "INSERT오류", "-", first_line(exc)))
                    continue
                stored = fetch_scalar(cur, f"SELECT DUMP({col}, 16) FROM {TABLE}")
                try:
                    back = cur.execute(f"SELECT {col} FROM {TABLE}").fetchone()[0]
                    result = "OK" if back == sample else f"깨짐 {back!r}"
                except Exception as exc:          # 디코딩 실패도 결과로 기록
                    result = f"읽기오류 {type(exc).__name__}"
                rows.append((combo, label, sample_name, result, stored, ""))
    except Exception as exc:
        rows.append((combo, "-", "-", f"연결/설정오류 {first_line(exc)}", "-", ""))
    finally:
        cn.close()
    return rows


def print_table(rows: list[tuple]) -> None:
    head = ("조합", "컬럼", "샘플", "왕복", "서버DUMP", "비고")
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(5)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths) + "  {}"
    print(fmt.format(*head))
    for row in rows:
        print(fmt.format(*row))


def run_matrix() -> int:
    print_environment()
    cn = connect()
    try:
        chosen = create_probe_table(cn)
    finally:
        cn.close()
    print("사용 가능한 컬럼 타입:", chosen or "없음")
    if not chosen:
        return 1
    rows = []
    try:
        for combo, apply in COMBOS.items():
            rows.extend(probe(combo, apply, chosen))
    finally:
        cn = connect()
        drop_table(cn, TABLE)
        cn.close()
    print()
    print_table(rows)
    print("\n판정: 서버DUMP 가 정상 바이트(VARCHAR=UTF-8 'f0,9f,98,80' / "
          "NVARCHAR=UTF-16 'd8,3d,de,0')인지 먼저 보고, 그다음 왕복 OK 여부를 본다.")
    return 0


def run_e2e(encoding: str, column: str) -> int:
    """pxa-db-connector 경로 — DbSettings(odbc_encoding=...) 가 실제로 먹는지 확인."""
    from sqlalchemy import text

    from pxa_db_connector import DbSettings, dispose_engine, init_engine, session_scope

    init_engine(DbSettings(
        dialect="tibero", dsn=env("DSN"), user=env("USER"),
        password=env("PASSWORD"), odbc_encoding=encoding,
    ))
    sample = "한글\U0001F600abc"
    try:
        with session_scope() as db:
            db.execute(text(f"CREATE TABLE {TABLE} (id NUMBER, body {column})"))
        with session_scope() as db:
            db.execute(
                text(f"INSERT INTO {TABLE} (id, body) VALUES (:id, :body)"),
                {"id": 1, "body": sample},
            )
        with session_scope() as db:
            got = db.execute(text(f"SELECT body FROM {TABLE} WHERE id = 1")).scalar_one()
        ok = got == sample
        print(f"e2e odbc_encoding={encoding!r} column={column!r}: "
              f"{'OK' if ok else f'깨짐 {got!r}'}")
        return 0 if ok else 1
    finally:
        try:
            with session_scope() as db:
                db.execute(text(f"DROP TABLE {TABLE}"))
        except Exception:
            pass
        dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--e2e", metavar="ENCODING",
                        help="pxa-db-connector 경로 검증 (예: utf-8, off)")
    parser.add_argument("--column", default="VARCHAR2(100 CHAR)",
                        help="--e2e 에서 쓸 컬럼 타입 (기본: VARCHAR2(100 CHAR))")
    args = parser.parse_args()
    if not env("DSN"):
        print("PXA_VERIFY_DSN / _USER / _PASSWORD 환경변수를 지정하세요.")
        return 2
    if args.e2e:
        return run_e2e(args.e2e, args.column)
    return run_matrix()


if __name__ == "__main__":
    sys.exit(main())
