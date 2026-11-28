"""ORM CRUD 리포지토리 테스트."""
import pytest
from pxa_db_connector import NotFoundError, RequiredFieldError

from pxa_db_connector import Repository, session_scope

from tests.conftest import Member


def test_create_and_get(db_engine):
    with session_scope() as db:
        created = Repository(Member, db).create(
            Member(username="bob", email="b@x.com")
        )
        assert created.id is not None
    with session_scope() as db:
        assert Repository(Member, db).get_or_404(1).username == "bob"


def test_create_validates_before_insert(db_engine):
    with pytest.raises(RequiredFieldError):
        with session_scope() as db:
            Repository(Member, db).create(Member(username="bob"))


def test_get_missing_raises_not_found(db_engine):
    with pytest.raises(NotFoundError) as exc:
        with session_scope() as db:
            Repository(Member, db).get_or_404(999)
    assert exc.value.code == "pxa-20004"


def test_update_and_delete(db_engine):
    with session_scope() as db:
        Repository(Member, db).create(Member(username="bob", email="b@x.com"))
    with session_scope() as db:
        Repository(Member, db).update(1, username="robert")
    with session_scope() as db:
        assert Repository(Member, db).get_or_404(1).username == "robert"
    with session_scope() as db:
        Repository(Member, db).delete(1)
    with session_scope() as db:
        assert Repository(Member, db).get(1) is None


def test_update_missing_raises_not_found(db_engine):
    with pytest.raises(NotFoundError):
        with session_scope() as db:
            Repository(Member, db).update(999, username="x")


def test_list(db_engine):
    with session_scope() as db:
        repo = Repository(Member, db)
        repo.create(Member(username="a", email="a@x.com"))
        repo.create(Member(username="b", email="b@x.com"))
    with session_scope() as db:
        assert len(Repository(Member, db).list()) == 2
