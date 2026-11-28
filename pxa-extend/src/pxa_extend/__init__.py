"""pxa-extend — PEP 네이밍 규칙 점검/강제.

**단독 사용 가능**: 다른 pxa 패키지에 의존하지 않는다.

두 가지 수단을 제공한다.

1. ``pxa-lint`` — flake8 + pep8-naming 을 프레임워크 표준 설정으로 실행한다.
2. ``assert_naming()`` / ``pxa-naming`` — 표준 라이브러리(ast)만으로 점검하므로
   flake8 이 없어도 동작한다. pytest 에 넣어 규칙을 **강제**할 때 쓴다.

    from pxa_extend import assert_naming

    def test_pep8_naming():
        assert_naming("src", "tests")
"""
from .lint import BUNDLED_CONFIG, main, naming_main
from .naming import (
    NamingError,
    NamingViolation,
    assert_naming,
    check_file,
    check_paths,
    check_source,
)

__version__ = "0.1.0"

__all__ = [
    "assert_naming",
    "check_paths",
    "check_file",
    "check_source",
    "NamingViolation",
    "NamingError",
    "BUNDLED_CONFIG",
    "main",
    "naming_main",
]
