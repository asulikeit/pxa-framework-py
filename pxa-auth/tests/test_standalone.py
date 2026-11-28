"""단독 사용 보장 테스트.

pxa_auth 코어가 다른 pxa 패키지를 import 하지 않는지 확인한다.
"""
import subprocess
import sys


def test_core_does_not_import_other_pxa_packages():
    code = (
        "import sys, pxa_auth;"
        "leaked=[m for m in sys.modules "
        "if m.startswith(('pxa_common','pxa_db_connector'))];"
        "print(leaked)"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert out.strip() == "[]", f"다른 pxa 패키지가 로드됨: {out}"


def test_core_modules_have_no_pxa_imports():
    import pathlib

    import pxa_auth
    root = pathlib.Path(pxa_auth.__file__).parent
    offenders = []
    for path in root.rglob("*.py"):
        if "integrations" in path.parts:      # 어댑터만 예외
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith(("import ", "from ")) and (
                "pxa_common" in stripped or "pxa_db_connector" in stripped
            ):
                offenders.append(f"{path.name}: {stripped}")
    assert offenders == [], offenders
