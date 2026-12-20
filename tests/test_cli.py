from deckprism.cli import main


def test_help_exits_ok(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    err = capsys.readouterr()
    assert "claim" in err.out
    assert "serve" in err.out
