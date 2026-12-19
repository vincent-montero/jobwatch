"""Tests du connecteur Workable sur fixtures réelles (aucun appel réseau)."""

from datetime import datetime

from helpers import SequenceStubClient, StubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.workable import fetch_jobs

HUGGINGFACE = Company(name="Hugging Face", category="tech", ats="workable", token="huggingface")
ASCENDIS = Company(
    name="Ascendis Pharma", category="biotech", ats="workable", token="ascendis-pharma"
)


def test_fetch_jobs_huggingface() -> None:
    """Parsing de la fixture réelle (page unique, pas de nextPage)."""
    client = StubClient(load_fixture("workable", "huggingface.json"))
    jobs = fetch_jobs(HUGGINGFACE, client)

    assert len(jobs) == 2
    assert client.requested_urls == [
        "https://apply.workable.com/api/v3/accounts/huggingface/jobs"
    ]
    assert client.requested_bodies == [{"query": ""}]

    job = jobs[0]
    assert job.company == "Hugging Face"
    assert job.ats == "workable"
    assert job.external_id == "DB4D7C0EC8"  # shortcode public
    assert job.title == "Senior Open-Source Python Engineer, ML Developer Tools - EMEA Remote"
    assert job.locations == ["France"]  # ville vide, pays seul
    assert job.url == "https://apply.workable.com/huggingface/j/DB4D7C0EC8"
    assert job.department == "Product"
    assert job.remote is True  # workplace = "remote"
    assert job.posted_at == datetime.fromisoformat("2026-09-21T00:00:00.000Z")


def test_workplace_mapping() -> None:
    """hybrid -> None, on_site -> False (convention partagée avec Lever)."""
    client = StubClient(load_fixture("workable", "ascendis-pharma.json"))
    jobs = fetch_jobs(ASCENDIS, client)

    assert len(jobs) == 2
    # 1re offre : workplace "hybrid"
    assert jobs[0].remote is None
    assert jobs[0].locations == ["Palo Alto, California, United States"]
    assert jobs[0].department == "Global Biometrics"
    # 2e offre : workplace "on_site", deux departments joints
    assert jobs[1].remote is False
    assert jobs[1].locations == ["Hellerup, Region of Southern Denmark, Denmark"]
    assert jobs[1].department == (
        "Endocrine and Rare Disease Medical Sciences, Clinical Operations, ERDMS"
    )


def test_pagination_par_curseur() -> None:
    """Le connecteur suit nextPage en renvoyant le curseur dans le corps (clé token)."""
    page1 = load_fixture("workable", "ascendis-pharma.json")
    page1 = {k: v for k, v in page1.items() if k != "_fixture_note"}
    page1["nextPage"] = "CURSOR_TEST"
    page2 = load_fixture("workable", "ascendis-pharma-page2.json")
    page2 = {k: v for k, v in page2.items() if k != "_fixture_note"}
    client = SequenceStubClient([page1, page2])

    jobs = fetch_jobs(ASCENDIS, client)

    assert len(jobs) == 3  # 2 offres page 1 + 1 offre page 2
    assert jobs[2].external_id == "56A7E2A50D"
    assert len(client.requested_urls) == 2
    # 2e appel : le curseur est renvoyé dans le corps sous la clé "token".
    assert client.requested_bodies[0] == {"query": ""}
    assert client.requested_bodies[1] == {"query": "", "token": "CURSOR_TEST"}
