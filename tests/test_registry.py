"""Test de coherence entre companies.yaml et les connecteurs disponibles."""

from jobwatch.config import load_companies
from jobwatch.connectors import FETCHERS


def test_all_configured_ats_have_a_connector() -> None:
    """Chaque ATS déclaré dans companies.yaml doit avoir un connecteur."""
    for company in load_companies():
        assert company.ats in FETCHERS, f"Pas de connecteur pour l'ATS '{company.ats}'"
