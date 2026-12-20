"""Tests du connecteur SuccessFactors sur fixtures réelles (aucun appel réseau).

Fixtures : pages de recherche HTML réelles sauvegardées le 2026-12-20.
Deux layouts testés : tuiles (Servier, Recordati) et tableau (Chiesi, LEO Pharma).
"""

import pytest
from helpers import SequenceStubTextClient, StubTextClient, load_fixture_text

from jobwatch.config import Company
from jobwatch.connectors.successfactors import _parse_token, fetch_jobs

SERVIER = Company(
    name="Servier",
    category="pharma",
    ats="successfactors",
    token="jobs.servier.com",
)
RECORDATI = Company(
    name="Recordati",
    category="pharma",
    ats="successfactors",
    token="careers.recordati.com",
)
CHIESI = Company(
    name="Chiesi",
    category="pharma",
    ats="successfactors",
    token="careers.chiesi.com",
)
LEO = Company(
    name="LEO Pharma",
    category="pharma",
    ats="successfactors",
    token="jobs.leo-pharma.com",
)


# --- Parsing du token ---


def test_parse_token_host_only() -> None:
    assert _parse_token("jobs.servier.com") == "jobs.servier.com"


def test_parse_token_full_url() -> None:
    assert _parse_token("https://jobs.servier.com") == "jobs.servier.com"


def test_parse_token_with_path() -> None:
    assert _parse_token("https://jobs.servier.com/search/") == "jobs.servier.com"


def test_parse_token_invalid() -> None:
    with pytest.raises(ValueError):
        _parse_token("")


# --- Layout tuiles (Servier) ---


def test_fetch_servier_tile_layout() -> None:
    """Servier utilise le layout tuiles : <ul id="job-tile-list">."""
    html = load_fixture_text("successfactors", "servier_page1.html")
    client = StubTextClient(html)
    jobs = fetch_jobs(SERVIER, client)

    assert len(jobs) > 0
    job = jobs[0]
    assert job.company == "Servier"
    assert job.ats == "successfactors"
    assert job.external_id
    assert job.title
    assert job.url.startswith("https://jobs.servier.com/job/")
    # Le premier job de la fixture est « Buyer ANCAC » à Bogota.
    assert job.title == "Buyer ANCAC"
    assert len(job.locations) > 0
    assert "Bogota" in job.locations[0]


def test_fetch_recordati_tile_layout() -> None:
    """Recordati utilise aussi le layout tuiles (20 offres/page)."""
    html = load_fixture_text("successfactors", "recordati_page1.html")
    client = StubTextClient(html)
    jobs = fetch_jobs(RECORDATI, client)

    assert len(jobs) > 0
    assert all(j.ats == "successfactors" for j in jobs)
    assert all(j.url.startswith("https://careers.recordati.com/") for j in jobs)


# --- Layout tableau (Chiesi, LEO Pharma) ---


def test_fetch_chiesi_table_layout() -> None:
    """Chiesi utilise le layout tableau : <table id="searchresults">."""
    html = load_fixture_text("successfactors", "chiesi_page1.html")
    client = StubTextClient(html)
    jobs = fetch_jobs(CHIESI, client)

    assert len(jobs) > 0
    job = jobs[0]
    assert job.company == "Chiesi"
    assert job.ats == "successfactors"
    assert job.title
    assert job.url.startswith("https://careers.chiesi.com/job/")


def test_fetch_leo_pharma_table_layout() -> None:
    """LEO Pharma utilise aussi le layout tableau."""
    html = load_fixture_text("successfactors", "leo_pharma_page1.html")
    client = StubTextClient(html)
    jobs = fetch_jobs(LEO, client)

    assert len(jobs) > 0
    assert all(j.ats == "successfactors" for j in jobs)
    assert all(j.url.startswith("https://jobs.leo-pharma.com/") for j in jobs)


# --- Pagination ---


def test_pagination_stops_on_empty_page() -> None:
    """Le fetch s'arrête quand une page ne contient plus d'offres."""
    html_page1 = load_fixture_text("successfactors", "servier_page1.html")
    html_empty = '<html><body><ul id="job-tile-list" aria-rowcount="0"></ul></body></html>'

    client = SequenceStubTextClient([html_page1, html_empty])
    jobs = fetch_jobs(SERVIER, client)

    # Doit s'arrêter après la page vide (2 appels).
    assert len(client.requested_urls) == 2
    assert len(jobs) > 0
