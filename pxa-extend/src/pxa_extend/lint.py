"""PEP 점검 러너 (``pxa-lint``).

프레임워크 표준 PEP 8 / pep8-naming 규칙을 내장 설정으로 실행한다.
각 프로젝트가 규칙을 따로 관리하지 않아도 동일한 기준으로 점검된다.

    pxa-lint                        # 기본 대상: src tests
    pxa-lint src/mypkg              # 대상 지정
    pxa-lint --config .flake8 src   # 프로젝트 설정으로 덮어쓰기
    pxa-naming src tests            # flake8 없이(표준 라이브러리만) 네이밍 점검

CI 에서는 종료코드가 0 이 아니면 빌드를 실패시키면 된다.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

BUNDLED_CONFIG = Path(__file__).parent / "resources" / "flake8.ini"

DEFAULT_TARGETS = ("src", "tests")

_FLAKE8_MISSING = 2
_NAMING_VIOLATION = 1


def _resolve_targets(args: list[str]) -> list[str]:
    targets = [a for a in args if not a.startswith("-")]
    if targets:
        return targets
    return [t for t in DEFAULT_TARGETS if Path(t).exists()] or ["."]


def main(argv: Optional[Sequence[str]] = None) -> int:
    """flake8 을 표준 설정으로 실행한다. 종료코드를 반환한다."""
    args = list(argv if argv is not None else sys.argv[1:])

    config = str(BUNDLED_CONFIG)
    if "--config" in args:
        index = args.index("--config")
        config = args[index + 1]
        del args[index:index + 2]

    if importlib.util.find_spec("flake8") is None:
        print(
            "flake8 이 설치되어 있지 않습니다. "
            'pip install "pxa-extend[lint]" 로 설치하거나, '
            "flake8 없이 동작하는 pxa-naming 을 사용하세요.",
            file=sys.stderr,
        )
        return _FLAKE8_MISSING

    options = [a for a in args if a.startswith("-")]
    command = [
        sys.executable, "-m", "flake8", "--config", config,
        *options, *_resolve_targets(args),
    ]
    return subprocess.call(command)


def naming_main(argv: Optional[Sequence[str]] = None) -> int:
    """``pxa-naming`` — flake8 없이 네이밍 규칙만 점검한다."""
    from .naming import check_paths

    args = list(argv if argv is not None else sys.argv[1:])
    targets = _resolve_targets(args)
    violations = check_paths(*targets)
    for violation in violations:
        print(violation)
    if violations:
        print(f"\n네이밍 규칙 위반 {len(violations)}건", file=sys.stderr)
        return _NAMING_VIOLATION
    print(f"네이밍 규칙 위반 없음 ({', '.join(targets)})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
