"""PEP 점검 러너(pxa-lint / pxa-naming) 테스트."""
from pxa_extend import BUNDLED_CONFIG, main, naming_main


def test_bundled_config_enables_pep8_naming():
    text = BUNDLED_CONFIG.read_text(encoding="utf-8")
    assert BUNDLED_CONFIG.is_file()
    assert "extend-select = N" in text          # pep8-naming(N8xx) 활성화


def test_lint_detects_naming_violation(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("class bad_name:\n    pass\n", encoding="utf-8")
    assert main([str(bad)]) != 0                # N801


def test_lint_passes_clean_file(tmp_path):
    good = tmp_path / "good.py"
    good.write_text("class GoodName:\n    pass\n", encoding="utf-8")
    assert main([str(good)]) == 0


def test_naming_cli_reports_violations(tmp_path, capsys):
    bad = tmp_path / "bad.py"
    bad.write_text("def badName():\n    pass\n", encoding="utf-8")
    assert naming_main([str(bad)]) == 1
    assert "PXA-N802" in capsys.readouterr().out


def test_naming_cli_passes_clean_file(tmp_path, capsys):
    good = tmp_path / "good.py"
    good.write_text("def good_name():\n    pass\n", encoding="utf-8")
    assert naming_main([str(good)]) == 0
    assert "위반 없음" in capsys.readouterr().out


def test_lint_reports_missing_flake8(tmp_path, capsys, monkeypatch):
    # flake8 미설치 환경에서는 설치 안내와 함께 종료코드 2 를 준다
    monkeypatch.setattr(
        "importlib.util.find_spec", lambda name: None
    )
    assert main([str(tmp_path)]) == 2
    assert "flake8" in capsys.readouterr().err
