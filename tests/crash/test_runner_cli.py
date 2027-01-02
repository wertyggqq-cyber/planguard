from __future__ import annotations
from tests.crash.runner import main

def test_runner_lists_catalog(capsys):
    assert main(["--list"])==0
    out=capsys.readouterr().out
    assert "W0\tW\t" in out and "B3u\tB\t" in out and "BL3\tblocked\t" in out

def test_runner_validates_catalog(capsys):
    assert main(["--validate-catalog"])==0
    assert "56 unique fixtures" in capsys.readouterr().out

def test_runner_rejects_unknown_fixture(capsys):
    assert main(["--fixture","NOT-A-FIXTURE"])==2
    assert "unknown fixture IDs" in capsys.readouterr().err
