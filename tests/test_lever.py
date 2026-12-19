"""Tests du connecteur Lever sur fixtures réelles (aucun appel réseau).

Fixtures structurelles : palantir et runlaminar sont des entreprises NON suivies,
utilisées pour valider le parsing (voir tests/fixtures/README.md).
"""

from datetime import UTC, datetime

from helpers import StubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.lever import fetch_jobs

AQEMIA = Company(name="Aqemia", category="biotech", ats="lever", token="aqemia.com")
PALANTIR = Company(name="Palantir", category="tech", ats="lever", token="palantir")
RUNLAMINAR = Company(name="Laminar", category="tech", ats="lever", token="runlaminar")


def test_fetch_jobs_parsing() -> None:
    """Parsing d'une réponse Lever réelle (board palantir, non suivi)."""
    client = StubClient(load_fixture("lever", "palantir.json"))
    jobs = fetch_jobs(PALANTIR, client)

    assert len(jobs) == 2
    assert client.requested_urls == ["https://api.lever.co/v0/postings/palantir?mode=json"]

    job = jobs[0]
    assert job.company == "Palantir"
    assert job.ats == "lever"
    assert job.external_id == "6ed76ce8-4156-4b60-b120-403538bd66cd"
    assert job.title == "Administrative Business Partner"
    assert job.url == "https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd"
    assert job.locations == ["Singapore, Singapore"]
    assert job.department == "Administrative"
    # workplaceType "hybrid" -> None (ni full remote ni full présentiel)
    assert job.remote is None
    # createdAt = 1786469891368 (millisecondes) -> datetime UTC
    assert job.posted_at == datetime.fromtimestamp(1786469891368 / 1000, tz=UTC)

    # 2e offre : workplaceType "onsite" -> remote False
    assert jobs[1].remote is False
    assert jobs[1].locations == ["London, United Kingdom"]


def test_department_fallback_team_preferred() -> None:
    """runlaminar a team ET department : team est préféré."""
    client = StubClient(load_fixture("lever", "runlaminar.json"))
    jobs = fetch_jobs(RUNLAMINAR, client)

    assert len(jobs) == 2
    # categories : team="Business Development", department="Sales & Marketing"
    assert jobs[0].department == "Business Development"


def test_empty_board_returns_empty_list() -> None:
    """Cas réel Aqemia : board existant mais sans offre active -> [] sans erreur."""
    client = StubClient(load_fixture("lever", "aqemia.com.json"))
    jobs = fetch_jobs(AQEMIA, client)

    assert jobs == []
    assert client.requested_urls == ["https://api.lever.co/v0/postings/aqemia.com?mode=json"]
