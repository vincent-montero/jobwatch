"""Tests du chargement de companies.yaml."""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from jobwatch.config import Company, load_companies


def test_load_real_companies_file() -> None:
    companies = load_companies()
    # Penser à mettre à jour ce test quand companies.yaml change.
    assert len(companies) == 106
    # Certaines entreprises sont documentées mais inactives (connecteur non implémenté).
    assert any(c.active for c in companies)
    assert any(not c.active for c in companies)
    # Tous les ATS déclarés doivent avoir un connecteur.
    assert {c.ats for c in companies} <= {
        "greenhouse",
        "ashby",
        "lever",
        "smartrecruiters",
        "successfactors",
        "workable",
        "workday",
        "phenom",
        "avature",
        "teamtailor",
        "jobvite",
        "unknown",
    }
    tokens = {c.token for c in companies}
    assert "mistral.ai" in tokens
    assert "aqemia.com" in tokens
    assert "Sobi" in tokens
    assert "huggingface" in tokens
    assert "ascendis-pharma" in tokens
    assert "https://sanofi.wd3.myworkdayjobs.com/SanofiCareers" in tokens
    assert "https://pfizer.wd1.myworkdayjobs.com/PfizerCareers" in tokens


def test_company_default_active() -> None:
    company = Company(name="Test", category="tech", ats="greenhouse", token="test")
    assert company.active is True


def test_missing_token_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        Company(name="Test", category="tech", ats="greenhouse")  # token manquant


def test_load_companies_invalid_entry(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.yaml"
    bad_file.write_text("companies: [ {name: Test} ]")  # entrée sans ats/token
    with pytest.raises(ValidationError):
        load_companies(bad_file)


def test_load_companies_malformed_yaml(tmp_path: Path) -> None:
    bad_file = tmp_path / "malformed.yaml"
    bad_file.write_text("companies: [unclosed")
    with pytest.raises(yaml.YAMLError):
        load_companies(bad_file)
