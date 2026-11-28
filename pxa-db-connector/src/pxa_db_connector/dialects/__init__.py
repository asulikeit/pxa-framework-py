"""pxa-db-connector 가 SQLAlchemy 에 추가로 등록하는 dialect."""
from sqlalchemy.dialects import registry


def register_dialects() -> None:
    """``tibero+pyodbc`` 를 SQLAlchemy 레지스트리에 등록한다(멱등).

    패키지를 설치하면 entry point 로도 등록되지만, editable 설치 직후처럼
    entry point 가 갱신되지 않은 환경에서도 동작하도록 런타임에 한 번 더 등록한다.
    """
    registry.register(
        "tibero.pyodbc",
        "pxa_db_connector.dialects.tibero",
        "TiberoDialect_pyodbc",
    )
