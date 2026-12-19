"""Tests de la CLI (sans réseau pour list-companies)."""

import pytest

from jobwatch.cli import main


def test_list_companies(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    monkeypatch.setattr("sys.argv", ["jobwatch", "list-companies"])
    main()
    output = capsys.readouterr().out
    assert "Owkin (ashby, token=owkin) [active]" in output
    assert "Anthropic (greenhouse, token=anthropic) [active]" in output


def test_unknown_command_exits_with_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["jobwatch", "commande-inconnue"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 2  # argparse quitte avec le code 2 sur usage invalide
