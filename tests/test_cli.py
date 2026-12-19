"""Tests de la CLI (sans réseau pour list-companies)."""

import pytest

from jobwatch.cli import main, select_companies
from jobwatch.config import Company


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


def make_company(name: str, token: str) -> Company:
    return Company(name=name, category="tech", ats="ashby", token=token)


def test_select_companies_substring_match() -> None:
    """Le filtre matche les sous-chaînes, sur le nom comme sur le token."""
    companies = [make_company("Mistral AI", "mistral.ai"), make_company("Owkin", "owkin")]

    assert select_companies(companies, "mistral") == [companies[0]]  # sous-chaîne du nom
    # Token, insensible à la casse :
    assert select_companies(companies, "MISTRAL.AI") == [companies[0]]
    assert select_companies(companies, "owk") == [companies[1]]
    assert select_companies(companies, None) == companies
    assert select_companies(companies, "inconnu") == []
