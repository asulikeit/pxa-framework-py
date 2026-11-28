"""DbSettings / URL 생성 테스트 — 설정 파일은 개발자 몫이다."""
import pytest

from pxa_db_connector import DbSettings


def test_odbc_is_the_default_connector():
    cfg = DbSettings()
    assert cfg.connector == "odbc"
    assert cfg.dialect == "mariadb"
    assert cfg.uses_odbc is True
    assert cfg.url.startswith("mariadb+pyodbc://")
    assert "driver=MariaDB+ODBC+3.2+Driver" in cfg.url


def test_odbc_url_carries_credentials_and_extra_params():
    cfg = DbSettings(
        host="h", port=3306, user="u", password="p", database="d",
        odbc_params={"charset": "utf8mb4"},
    )
    assert cfg.url == (
        "mariadb+pyodbc://u:p@h:3306/d"
        "?driver=MariaDB+ODBC+3.2+Driver&charset=utf8mb4"
    )


def test_odbc_driver_name_can_be_overridden():
    cfg = DbSettings(odbc_driver="MariaDB ODBC 3.1 Driver")
    assert "driver=MariaDB+ODBC+3.1+Driver" in cfg.url


def test_native_connector_switch_changes_driver_only():
    # connector 만 바꾸면 네이티브 드라이버로 붙는다 (코드 변경 없음)
    cfg = DbSettings(connector="native", host="h", port=3306,
                     user="u", password="p", database="d")
    assert cfg.url == "mariadb+pymysql://u:p@h:3306/d"


def test_postgresql_switch_by_dialect_only():
    # dialect 만 바꾸면 DB 가 교체된다
    cfg = DbSettings(dialect="postgresql", connector="native", host="h",
                     port=5432, user="u", password="p", database="d")
    assert cfg.url == "postgresql+psycopg://u:p@h:5432/d"


def test_mssql_uses_odbc():
    cfg = DbSettings(dialect="mssql", host="h", port=1433,
                     user="u", password="p", database="d")
    assert cfg.url.startswith("mssql+pyodbc://u:p@h:1433/d?")
    assert "driver=ODBC+Driver+17" in cfg.url


def test_sqlite_ignores_connector():
    cfg = DbSettings(dialect="sqlite", database="/tmp/a.db")
    assert cfg.url == "sqlite:////tmp/a.db"
    assert cfg.is_sqlite is True
    assert cfg.uses_odbc is False


def test_special_characters_are_url_encoded():
    # 비밀번호에 @ : / 가 있어도 URL 이 깨지지 않아야 한다
    cfg = DbSettings(connector="native", host="h", port=3306, user="u",
                     password="p@ss:w/rd", database="d")
    assert cfg.url == "mariadb+pymysql://u:p%40ss%3Aw%2Frd@h:3306/d"


def test_masked_url_hides_password():
    cfg = DbSettings(connector="native", user="u", password="s3cret!")
    assert "s3cret" not in cfg.masked_url
    assert cfg.masked_url.startswith("mariadb+pymysql://u:***@")


def test_password_is_not_in_repr():
    # 설정 객체가 로그에 찍혀도 비밀번호가 남지 않아야 한다
    assert "s3cret" not in repr(DbSettings(password="s3cret!"))


def test_unsupported_combination_raises_with_hint():
    # PostgreSQL 은 SQLAlchemy 에 pyodbc 드라이버가 없다
    with pytest.raises(ValueError, match="native"):
        DbSettings(dialect="postgresql", connector="odbc").url


def test_unsupported_dialect_raises():
    with pytest.raises(ValueError):
        DbSettings(dialect="oracle").url


def test_developer_supplies_own_values():
    # 개발자가 자신의 config 체계에서 값을 뽑아 넣는 방식
    my_config = {"db": {"host": "db.internal", "pool": 20}}
    cfg = DbSettings(host=my_config["db"]["host"],
                     pool_size=my_config["db"]["pool"])
    assert cfg.host == "db.internal"
    assert cfg.pool_size == 20
