"""Tests du connecteur Ashby sur fixtures réelles (aucun appel réseau)."""

from datetime import datetime

from helpers import StubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.ashby import fetch_jobs

OWKIN = Company(name="Owkin", category="tech", ats="ashby", token="owkin")


def test_fetch_jobs_owkin() -> None:
    client = StubClient(load_fixture("ashby", "owkin.json"))
    jobs = fetch_jobs(OWKIN, client)

    assert len(jobs) == 2
    assert client.requested_urls == ["https://api.ashbyhq.com/posting-api/job-board/owkin"]

    job = jobs[0]
    assert job.company == "Owkin"
    assert job.ats == "ashby"
    assert job.external_id == "9de3763d-8987-47dc-988d-1fa6a82d52a2"
    assert job.title == "Research Scientist – Foundation Models and Multimodal AI"
    assert job.url == "https://jobs.ashbyhq.com/owkin/9de3763d-8987-47dc-988d-1fa6a82d52a2"
    # Lieu principal "Paris " (espace traînant nettoyé) + lieux secondaires.
    assert job.locations == ["Paris", "Germany", "France", "UK"]
    assert job.department == "R&TECH"
    assert job.remote is True
    assert job.posted_at == datetime.fromisoformat("2026-11-13T14:20:50.414+00:00")


def test_secondary_location_remote() -> None:
    """La 2e offre Owkin liste "Remote" parmi ses lieux secondaires."""
    client = StubClient(load_fixture("ashby", "owkin.json"))
    jobs = fetch_jobs(OWKIN, client)

    assert jobs[1].locations == ["Paris", "France", "Remote", "UK"]
