"""Test de coherence entre companies.yaml et les connecteurs disponibles."""

from jobwatch.config import load_companies
from jobwatch.connectors import FETCHERS

# ATS documentés mais dont le connecteur n'est pas encore implémenté.
# Ces entreprises sont en active: false dans companies.yaml.
KNOWN_UNIMPLEMENTED_ATS = {"phenom", "avature", "teamtailor", "jobvite", "unknown"}


def test_all_configured_ats_have_a_connector() -> None:
    """Chaque ATS d'une entreprise ACTIVE doit avoir un connecteur."""
    for company in load_companies():
        if not company.active:
            continue
        assert company.ats in FETCHERS, (
            f"Pas de connecteur pour l'ATS '{company.ats}' "
            f"(entreprise active: {company.name})"
        )


def test_inactive_ats_are_known_unimplemented() -> None:
    """Les ATS des entreprises inactives doivent être dans la liste connue."""
    for company in load_companies():
        if company.active:
            continue
        assert company.ats in KNOWN_UNIMPLEMENTED_ATS or company.ats in FETCHERS, (
            f"ATS '{company.ats}' inattendu pour entreprise inactive: {company.name}"
        )
