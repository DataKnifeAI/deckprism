import os
import stat

from deckprism.cli import main
from deckprism.secrets import load_access_url

URL = "https://user:***@bridge.example/simplefin"


def test_help_exits_ok(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    err = capsys.readouterr()
    assert "claim" in err.out
    assert "serve" in err.out
    assert "stage-secret" in err.out


def test_stage_secret_cli(tmp_path, capsys):
    src = tmp_path / "src"
    dest = tmp_path / "dest" / "access-url"
    src.write_text(URL + "\n", encoding="utf-8")
    os.chmod(src, 0o640)
    assert main(["stage-secret", "--src", str(src), "--dest", str(dest)]) == 0
    out = capsys.readouterr()
    assert URL not in out.out
    assert URL not in out.err
    assert stat.S_IMODE(dest.stat().st_mode) == 0o600
    assert load_access_url(dest) == URL
