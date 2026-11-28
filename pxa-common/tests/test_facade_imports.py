"""FastAPI 파사드 테스트 (fastapi/pydantic 비노출)."""
import subprocess
import sys

import pytest

from pxa_common import fastapi as facade


def test_exported_symbols_are_available():
    for name in facade.__all__:
        assert getattr(facade, name) is not None


def test_unknown_symbol_raises_attribute_error():
    with pytest.raises(AttributeError):
        facade.NotARealSymbol


def test_importing_pxa_common_does_not_require_httpx():
    """운영 환경에는 httpx 가 없다. import 만으로 httpx 를 끌어오면 안 된다."""
    code = (
        "import sys, pxa_common;"
        "print('httpx' in sys.modules)"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert out.strip() == "False"


def test_test_client_is_loaded_on_demand():
    assert facade.TestClient.__name__ == "TestClient"
