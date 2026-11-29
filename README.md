# pxa-framework

FastAPI 기반 **주니어 개발자용 공통 모듈 모음**. 네 개의 독립 패키지로 나뉘어 있고, **서로 의존하지 않습니다.** 필요한 것만 골라 설치해서 씁니다.

| 패키지 | 하는 일 | 의존성 |
|---|---|---|
| [pxa-common](pxa-common/README.md) | 로깅 · 예외/에러코드 · config 파일 관리 · 표준 응답 포맷 · 메시지 카탈로그 | fastapi, pydantic, PyYAML |
| [pxa-auth](pxa-auth/README.md) | 인증 (Opaque Token + Redis + HttpOnly 쿠키) · 사용자 DB | fastapi, redis |
| [pxa-db-connector](pxa-db-connector/README.md) | ODBC 연결 · 커넥션풀 · 트랜잭션 · ORM/SQL 혼용 | SQLAlchemy |
| [pxa-extend](pxa-extend/README.md) | PEP 네이밍 규칙 점검·강제 | 없음(표준 라이브러리) |

예를 들어 **FastAPI 로 직접 개발하면서 인증만 위임**하고 싶으면 `pxa-auth` 하나만 설치하면 됩니다.

```bash
pip install pxa-auth
```

함께 쓰고 싶을 때만 통합 어댑터를 **명시적으로 한 줄** 호출합니다. 암묵적인 자동 감지는 없습니다.

```python
from pxa_auth.integrations.pxa_common import use_pxa_common
use_pxa_common(app)      # 인증 응답을 pxa-common 표준 포맷으로
```

전체를 함께 쓰는 예제는 [example/main.py](example/main.py) 를 보세요.

---

## 환경

- Python 3.13 / FastAPI 0.133 / Starlette 1.3.1
- 라이선스: **Apache License 2.0**
- 네 패키지 모두 공개 PyPI 에 게시되어 있습니다.

| 패키지 | 버전 | PyPI |
|---|---|---|
| pxa-common | 0.1.1 | <https://pypi.org/project/pxa-common/> |
| pxa-auth | 0.1.0 | <https://pypi.org/project/pxa-auth/> |
| pxa-db-connector | 0.1.0 | <https://pypi.org/project/pxa-db-connector/> |
| pxa-extend | 0.1.0 | <https://pypi.org/project/pxa-extend/> |

> `pxa-common` 0.1.0 은 라이선스 표기가 `LicenseRef-Proprietary` 인 채로 발행되었습니다. PyPI 는 같은 버전 재업로드를 허용하지 않아 **0.1.1** 을 Apache-2.0 으로 다시 발행했습니다. `pxa-common>=0.1.1` 을 쓰세요.

## 응답 규약 (pxa-common)

모든 응답의 **HTTP status 는 항상 200**이고, 정상/비정상은 애플리케이션 코드로 구분합니다.

```json
{ "success": true, "code": "pxa-10000", "message": "정상 처리되었습니다.", "result": {} }
```

`pxa-10000` 정상 / `pxa-2xxxx` 비정상 (`20001` 검증, `20002` 필수값 누락, `20003` 미인증, `20004` 없음, `20005` 권한, `20006` DB, `20007` 중복)

개발자는 결과와 메시지만 채웁니다.

```python
return ApiResponse.ok(result=item, message="조회 성공")
raise NotFoundError("주문 없음")        # -> HTTP 200 + pxa-20004
```

## 설정

환경값은 코드가 아니라 [config/config.yaml](config/config.yaml) 에 둡니다. 파일 경로는 `PXA_CONFIG`, 개별 값은 `PXA_DB__HOST` 형식의 환경변수로 덮어씁니다.

config 파일을 **읽는 주체는 pxa-common 뿐**입니다. `pxa-auth` / `pxa-db-connector` 는 설정 파일을 읽지 않고 `AuthSettings` / `DbSettings` 객체만 받습니다(설정 방식에 묶이지 않기 위해서).

## 테스트

pytest 는 **외부 서버 없이** 돌아갑니다 (Redis 는 fakeredis, DB 는 sqlite/인메모리).

```bash
cd pxa-common       && pytest      # 28 passed
cd pxa-auth         && pytest      # 56 passed
cd pxa-db-connector && pytest      # 46 passed
cd pxa-extend       && pytest      # 30 passed
```

실 서버(제공된 MariaDB / Redis) 연동은 pytest 와 분리된 검증 스크립트로 확인합니다.

```bash
python pxa-db-connector/scripts/verify_mariadb_odbc.py   # ODBC + 풀 + 트랜잭션 + ORM/SQL
python pxa-auth/scripts/verify_redis_session.py          # 로그인→쿠키→보호API→로그아웃
python pxa-auth/scripts/verify_user_db.py                # 사용자 DB dialect/connector 교체
```

## PEP 점검

프로젝트마다 `.flake8` 을 두지 않고 `pxa-extend` 의 내장 표준 설정을 씁니다.

```bash
pxa-lint                 # flake8 + pep8-naming (표준 설정 내장)
pxa-naming src tests     # flake8 없이 네이밍만 점검
```

테스트에 아래 한 줄을 넣으면 네이밍 규칙이 **강제**됩니다.

```python
from pxa_extend import assert_naming

def test_pep8_naming():
    assert_naming("src", "tests")
```

## 디렉토리 구조

```
pxa-framework/
├── config/config.yaml       # 환경설정 예시 (pxa-common 이 읽는다)
├── example/main.py          # 네 패키지를 함께 쓰는 예제
├── pxa-common/              # 로깅·예외·설정·응답포맷·메시지
├── pxa-auth/                # 인증 + 사용자 DB (+ scripts/ 실서버 검증)
├── pxa-db-connector/        # ODBC·풀·트랜잭션·ORM/SQL (+ scripts/)
├── pxa-extend/              # PEP 네이밍 점검·강제
└── src/pxa/                 # ⚠ 구버전 단일 패키지 (아래 참고)
```

> **`src/pxa` 는 네 패키지로 분리되기 전의 단일 패키지입니다.** 같은 기능(인증·DB·응답포맷)을 중복 구현하고 있고 더 이상 갱신되지 않습니다. 새 코드는 `pxa-*` 패키지를 쓰고, 이 디렉토리(및 루트 `pyproject.toml`, `tests/`, `.flake8`)는 정리 대상입니다.
