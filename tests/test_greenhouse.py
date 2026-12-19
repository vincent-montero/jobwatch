"""Tests du connecteur Greenhouse sur fixtures réelles (aucun appel réseau)."""

from datetime import datetime

from helpers import StubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.greenhouse import fetch_jobs

ANTHROPIC = Company(name="Anthropic", category="tech", ats="greenhouse", token="anthropic")
ISOMORPHIC = Company(
    name="Isomorphic Labs", category="biotech", ats="greenhouse", token="isomorphiclabs"
)


def test_fetch_jobs_anthropic() -> None:
    client = StubClient(load_fixture("greenhouse", "anthropic.json"))
    jobs = fetch_jobs(ANTHROPIC, client)

    assert len(jobs) == 2
    # L'URL appelée est bien celle de l'API Greenhouse avec le bon token.
    assert client.requested_urls == [
        "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs"
    ]

    job = jobs[0]
    assert job.company == "Anthropic"
    assert job.ats == "greenhouse"
    assert job.external_id == "4461450008"
    assert job.title == "Account Executive, AI Native"
    assert job.url == "https://job-boards.greenhouse.io/anthropic/jobs/4461450008"
    # location.name = "New York City, NY; San Francisco, CA | New York City, NY"
    assert job.locations == ["New York City, NY", "San Francisco, CA"]
    assert job.department == "Sales"
    # metadata "Location Type: On-Site" -> remote False
    assert job.remote is False
    assert job.posted_at == datetime.fromisoformat("2024-12-20T13:53:38-05:00")

    # 2e offre : lieu unique, sans séparateur.
    assert jobs[1].locations == ["London, UK"]


def test_fetch_jobs_without_metadata() -> None:
    """Isomorphic Labs ne fournit pas de metadata : remote reste inconnu (None)."""
    client = StubClient(load_fixture("greenhouse", "isomorphiclabs.json"))
    jobs = fetch_jobs(ISOMORPHIC, client)

    assert len(jobs) == 2
    job = jobs[0]
    assert job.locations == ["Cambridge, MA"]
    assert job.department == "Clinical"  # "Clinical " nettoyé des espaces traînants
    assert job.remote is None
