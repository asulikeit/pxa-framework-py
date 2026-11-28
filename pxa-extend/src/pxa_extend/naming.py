"""PEP 8 네이밍 규칙 점검기 (표준 라이브러리만 사용).

flake8 설치 여부와 무관하게 동작하므로, **pytest 안에 넣어 네이밍 규칙을
강제**할 수 있다. CI 에서 flake8 을 못 쓰는 환경에서도 그대로 쓴다.

    # tests/test_naming.py  — 프로젝트에 한 줄만 넣으면 규칙이 강제된다
    from pxa_extend import assert_naming

    def test_pep8_naming():
        assert_naming("src", "tests")

점검 규칙 (PEP 8 / pep8-naming 대응):

===========  =========================================================
 코드         내용
===========  =========================================================
 PXA-N801     클래스명은 CapWords (``UserAccount``)
 PXA-N802     함수/메서드명은 lower_snake_case (``get_user``)
 PXA-N803     인자명은 lower_snake_case (``user_id``)
 PXA-N806     함수 안 지역변수는 lower_snake_case
 PXA-N815     클래스 속성은 lower_snake_case 또는 UPPER_CASE
 PXA-N816     모듈 전역변수는 lower_snake_case 또는 UPPER_CASE
 PXA-N999     모듈(파일)명은 lower_snake_case
===========  =========================================================
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

# CapWords: 선행 밑줄 허용, 밑줄 포함 금지
_CAP_WORDS = re.compile(r"^_?[A-Z][a-zA-Z0-9]*$")
# lower_snake_case: 앞뒤 밑줄(dunder 포함) 허용, 대문자 금지
_SNAKE_CASE = re.compile(r"^_{0,2}[a-z][a-z0-9_]*_{0,2}$")
# 상수: UPPER_SNAKE_CASE
_UPPER_CASE = re.compile(r"^_{0,2}[A-Z][A-Z0-9_]*$")
_MODULE_NAME = re.compile(r"^_{0,2}[a-z][a-z0-9_]*$")
# "# noqa" / "# noqa: N802, PXA-N815"
_NOQA = re.compile(r"#\s*noqa(?::\s*(?P<codes>[A-Za-z0-9\-, ]+))?", re.I)

DEFAULT_EXCLUDE = (
    ".git", "__pycache__", "build", "dist", ".venv", "venv",
    ".pytest_cache", ".mypy_cache", ".tox", "node_modules",
)
# 관례상 예외로 두는 이름 ('_' 은 값을 버린다는 뜻)
_ALLOWED_ARGS = frozenset({"self", "cls", "_"})
_THROWAWAY = frozenset({"_", "__"})
# 타입 별칭을 만드는 호출 — 이 값을 받는 이름은 CapWords 를 허용한다
_TYPE_FACTORIES = frozenset(
    {"TypeVar", "NewType", "ParamSpec", "TypeVarTuple"}
)


@dataclass(frozen=True)
class NamingViolation:
    """네이밍 규칙 위반 1건."""

    file: str
    line: int
    code: str
    name: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.code} {self.message}"


class NamingError(AssertionError):
    """네이밍 규칙 위반이 있을 때 발생한다."""

    def __init__(self, violations: list[NamingViolation]):
        self.violations = violations
        joined = "\n".join(f"  {v}" for v in violations)
        super().__init__(
            f"PEP 8 네이밍 규칙 위반 {len(violations)}건:\n{joined}"
        )


def _is_snake(name: str) -> bool:
    return bool(_SNAKE_CASE.match(name))


def _is_constant(name: str) -> bool:
    return bool(_UPPER_CASE.match(name))


def _is_type_alias(node: ast.stmt) -> bool:
    """``Authenticator = Callable[...]`` 같은 타입 별칭인지 판별한다.

    PEP 8 은 타입 별칭에 CapWords 를 쓰도록 하므로 변수 규칙에서 제외한다.
    """
    value = getattr(node, "value", None)
    if isinstance(value, (ast.Subscript, ast.BinOp)):     # Callable[...] / A | B
        return True
    if isinstance(value, ast.Call):
        func = value.func
        name = func.attr if isinstance(func, ast.Attribute) else \
            getattr(func, "id", "")
        return name in _TYPE_FACTORIES
    return False


def _assigned_names(node: ast.stmt) -> Iterator[tuple[str, int]]:
    """대입문에서 이름과 줄번호를 뽑는다 (튜플 대입 포함)."""
    targets: list[ast.expr] = []
    if isinstance(node, ast.Assign):
        targets = list(node.targets)
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
        targets = [node.target]
    for target in targets:
        for sub in ast.walk(target):
            if isinstance(sub, ast.Name):
                yield sub.id, sub.lineno


class _ModuleChecker(ast.NodeVisitor):
    """한 모듈의 AST 를 훑으며 위반을 수집한다."""

    def __init__(self, filename: str):
        self.filename = filename
        self.violations: list[NamingViolation] = []
        self._scope: list[str] = []          # "class" | "function"

    def _add(self, node: ast.AST, code: str, name: str, message: str) -> None:
        self.violations.append(
            NamingViolation(self.filename, node.lineno, code, name, message)
        )

    # ---- 정의 ----
    def visit_ClassDef(self, node: ast.ClassDef) -> None:  # noqa: N802
        if not _CAP_WORDS.match(node.name):
            self._add(node, "PXA-N801", node.name,
                      f"클래스명 '{node.name}' 은 CapWords 여야 합니다.")
        self._scope.append("class")
        self.generic_visit(node)
        self._scope.pop()

    def _visit_function(self, node) -> None:
        if not _is_snake(node.name):
            self._add(node, "PXA-N802", node.name,
                      f"함수명 '{node.name}' 은 lower_snake_case 여야 합니다.")
        args = node.args
        every = [
            *args.posonlyargs, *args.args, *args.kwonlyargs,
            *([args.vararg] if args.vararg else []),
            *([args.kwarg] if args.kwarg else []),
        ]
        for arg in every:
            if arg.arg not in _ALLOWED_ARGS and not _is_snake(arg.arg):
                self._add(arg, "PXA-N803", arg.arg,
                          f"인자명 '{arg.arg}' 은 lower_snake_case 여야 합니다.")
        self._scope.append("function")
        self.generic_visit(node)
        self._scope.pop()

    visit_FunctionDef = _visit_function          # noqa: N815
    visit_AsyncFunctionDef = _visit_function     # noqa: N815

    # ---- 대입 ----
    def _visit_assign(self, node: ast.stmt) -> None:
        scope = self._scope[-1] if self._scope else "module"
        code, label = {
            "function": ("PXA-N806", "지역변수"),
            "class": ("PXA-N815", "클래스 속성"),
            "module": ("PXA-N816", "전역변수"),
        }[scope]
        type_alias = scope != "function" and _is_type_alias(node)
        for name, _ in _assigned_names(node):
            if name in _THROWAWAY or _is_snake(name) or _is_constant(name):
                continue
            if type_alias and _CAP_WORDS.match(name):
                continue
            self._add(
                node, code, name,
                f"{label} '{name}' 은 lower_snake_case 또는 "
                "UPPER_CASE 여야 합니다.",
            )
        self.generic_visit(node)

    visit_Assign = _visit_assign          # noqa: N815
    visit_AnnAssign = _visit_assign       # noqa: N815
    visit_AugAssign = _visit_assign       # noqa: N815


def _noqa_lines(source: str) -> dict[int, set[str]]:
    """'# noqa' 가 달린 줄번호 -> 억제 코드 집합 (빈 집합이면 전체 억제)."""
    suppressed: dict[int, set[str]] = {}
    for number, line in enumerate(source.splitlines(), start=1):
        found = _NOQA.search(line)
        if found:
            codes = found.group("codes") or ""
            suppressed[number] = {
                c.strip().upper() for c in codes.split(",") if c.strip()
            }
    return suppressed


def _is_suppressed(
    violation: NamingViolation, suppressed: dict[int, set[str]]
) -> bool:
    codes = suppressed.get(violation.line)
    if codes is None:
        return False
    # 빈 집합은 그 줄 전체를 억제한다. 'PXA-N802' 는 'N802' 로도 지정할 수 있다.
    return not codes or bool(
        codes & {violation.code, violation.code.removeprefix("PXA-")}
    )


def check_source(source: str, filename: str = "<string>") -> list[NamingViolation]:
    """소스 문자열을 점검한다. 문법 오류는 위반으로 보고한다."""
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        return [NamingViolation(
            filename, exc.lineno or 0, "PXA-E999", filename,
            f"구문 오류로 점검할 수 없습니다: {exc.msg}",
        )]
    checker = _ModuleChecker(filename)
    checker.visit(tree)
    suppressed = _noqa_lines(source)
    return [v for v in checker.violations if not _is_suppressed(v, suppressed)]


def check_file(path: Path) -> list[NamingViolation]:
    """파일 하나를 점검한다 (모듈명 규칙 포함)."""
    violations = []
    stem = path.stem
    if stem != "__init__" and not _MODULE_NAME.match(stem):
        violations.append(NamingViolation(
            str(path), 1, "PXA-N999", stem,
            f"모듈명 '{path.name}' 은 lower_snake_case 여야 합니다.",
        ))
    violations.extend(
        check_source(path.read_text(encoding="utf-8"), str(path))
    )
    return violations


def _iter_python_files(
    targets: Iterable[str], exclude: Iterable[str]
) -> Iterator[Path]:
    skip = set(exclude)
    for target in targets:
        path = Path(target)
        if path.is_file():
            yield path
        elif path.is_dir():
            for found in sorted(path.rglob("*.py")):
                if not skip.intersection(found.parts):
                    yield found


def check_paths(
    *targets: str, exclude: Iterable[str] = DEFAULT_EXCLUDE
) -> list[NamingViolation]:
    """파일/디렉토리를 점검하고 위반 목록을 반환한다."""
    violations: list[NamingViolation] = []
    for path in _iter_python_files(targets or ("src",), exclude):
        violations.extend(check_file(path))
    return violations


def assert_naming(
    *targets: str, exclude: Iterable[str] = DEFAULT_EXCLUDE
) -> None:
    """위반이 있으면 NamingError 를 발생시킨다 (pytest/CI 용)."""
    violations = check_paths(*targets, exclude=exclude)
    if violations:
        raise NamingError(violations)
