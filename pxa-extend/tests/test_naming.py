"""PEP 8 네이밍 점검기 테스트 (flake8 불필요)."""
import pytest

from pxa_extend import (
    NamingError,
    assert_naming,
    check_paths,
    check_source,
)


def _codes(source: str) -> list[str]:
    return [v.code for v in check_source(source)]


def test_class_must_be_cap_words():
    assert "PXA-N801" in _codes("class bad_name:\n    pass\n")
    assert _codes("class GoodName:\n    pass\n") == []


def test_function_must_be_snake_case():
    assert "PXA-N802" in _codes("def badName():\n    pass\n")
    assert _codes("def good_name():\n    pass\n") == []


def test_async_function_is_checked():
    assert "PXA-N802" in _codes("async def badName():\n    pass\n")


def test_method_and_argument_names():
    source = "class Api:\n    def getUser(self, userId):\n        return userId\n"
    assert set(_codes(source)) == {"PXA-N802", "PXA-N803"}


def test_self_and_cls_are_allowed():
    source = (
        "class Api:\n"
        "    @classmethod\n"
        "    def build(cls, *args, **kwargs):\n"
        "        return cls\n"
    )
    assert _codes(source) == []


def test_local_variable_must_be_snake_case():
    assert "PXA-N806" in _codes("def run():\n    userName = 1\n    return userName\n")


def test_constants_are_allowed():
    assert _codes("MAX_SIZE = 10\n") == []
    assert _codes("class C:\n    DEFAULT_TTL = 60\n") == []


def test_global_mixed_case_is_reported():
    assert "PXA-N816" in _codes("maxSize = 10\n")


def test_class_attribute_mixed_case_is_reported():
    assert "PXA-N815" in _codes("class C:\n    maxSize = 10\n")


def test_annotated_and_tuple_assignment_are_checked():
    assert "PXA-N816" in _codes("maxSize: int = 10\n")
    assert "PXA-N816" in _codes("okName, badName = 1, 2\n")


def test_type_alias_may_use_cap_words():
    # PEP 8 은 타입 별칭에 CapWords 를 쓴다
    assert _codes("Authenticator = Callable[[str], int]\n") == []
    assert _codes("Number = int | float\n") == []
    assert _codes('Model = TypeVar("Model")\n') == []
    assert _codes('UserId = typing.NewType("UserId", int)\n') == []


def test_cap_words_variable_that_is_not_a_type_alias_is_reported():
    assert "PXA-N816" in _codes("MaxSize = 10\n")


def test_type_alias_exception_does_not_apply_inside_functions():
    source = "def run():\n    Value = compute()[0]\n    return Value\n"
    assert "PXA-N806" in _codes(source)


def test_throwaway_underscore_is_allowed():
    assert _codes("def run(text):\n    _, rest = text.split(':')\n    return rest\n") == []


def test_dunder_and_private_names_are_allowed():
    source = (
        "class C:\n"
        "    def __init__(self):\n"
        "        self._value = 1\n"
        "    def _helper(self):\n"
        "        return self._value\n"
    )
    assert _codes(source) == []


def test_noqa_suppresses_violation():
    assert _codes("def badName():  # noqa\n    pass\n") == []
    assert _codes("def badName():  # noqa: N802\n    pass\n") == []
    assert _codes("def badName():  # noqa: PXA-N802\n    pass\n") == []


def test_noqa_with_other_code_does_not_suppress():
    assert "PXA-N802" in _codes("def badName():  # noqa: N801\n    pass\n")


def test_syntax_error_is_reported_not_raised():
    violations = check_source("def (:\n")
    assert [v.code for v in violations] == ["PXA-E999"]


def test_module_name_must_be_snake_case(tmp_path):
    (tmp_path / "BadModule.py").write_text("x = 1\n", encoding="utf-8")
    assert [v.code for v in check_paths(str(tmp_path))] == ["PXA-N999"]


def test_dunder_init_module_is_allowed(tmp_path):
    (tmp_path / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    assert check_paths(str(tmp_path)) == []


def test_excluded_directories_are_skipped(tmp_path):
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    (cache / "badName.py").write_text("def badName():\n    pass\n", encoding="utf-8")
    assert check_paths(str(tmp_path)) == []


def test_assert_naming_raises_with_details(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("class bad_name:\n    pass\n", encoding="utf-8")
    with pytest.raises(NamingError) as exc:
        assert_naming(str(bad))
    assert "PXA-N801" in str(exc.value)
    assert exc.value.violations[0].line == 1


def test_assert_naming_passes_on_clean_source(tmp_path):
    good = tmp_path / "good.py"
    good.write_text("class GoodName:\n    pass\n", encoding="utf-8")
    assert assert_naming(str(good)) is None


def test_own_source_follows_the_rules():
    """점검기 자신도 규칙을 지킨다."""
    assert_naming("src", "tests")
