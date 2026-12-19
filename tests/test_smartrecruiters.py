"""Tests du connecteur SmartRecruiters sur fixtures réelles (aucun appel réseau)."""

from datetime import datetime

from helpers import SequenceStubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.smartrecruiters import fetch_jobs

SOBI = Company(name="Sobi", category="pharma", ats="smartrecruiters", token="Sobi")


def test_fetch_jobs_sobi() -> None:
    """Parsing de la fixture réelle + arrêt sur page vide (totalFound=83 réel)."""
    fixture = load_fixture("smartrecruiters", "sobi.json")
    empty_page = {"content": [], "totalFound": 83, "offset": 2, "limit": 100}
    client = SequenceStubClient([fixture, empty_page])
    jobs = fetch_jobs(SOBI, client)

    assert len(jobs) == 2
    assert client.requested_urls == [
        "https://api.smartrecruiters.com/v1/companies/Sobi/postings?limit=100&offset=0",
        "https://api.smartrecruiters.com/v1/companies/Sobi/postings?limit=100&offset=2",
    ]

    job = jobs[0]
    assert job.company == "Sobi"
    assert job.ats == "smartrecruiters"
    assert job.external_id == "744000167961238"
    assert job.title.endswith("Boston North")  # espace traînant nettoyé
    assert job.title == job.title.strip()
    assert job.locations == ["Boston, MA, United States"]  # fullLocation
    assert job.url == "https://jobs.smartrecruiters.com/Sobi/744000167961238"
    # department est {} dans la réponse : repli sur function.label
    assert job.department == "Science"
    assert job.remote is True  # location.remote = true
    assert job.posted_at == datetime.fromisoformat("2026-12-18T20:38:11.754Z")

    # 2e offre : autre fonction, autre lieu.
    assert jobs[1].locations == ["Montreal, QC, Canada"]
    assert jobs[1].department == "Sales"


def test_pagination_offset_accumulates_pages() -> None:
    """Deux pages de une offre chacune : le connecteur accumule et s'arrête à totalFound."""
    fixture = load_fixture("smartrecruiters", "sobi.json")
    job1, job2 = fixture["content"]
    page1 = {"content": [job1], "totalFound": 2, "offset": 0, "limit": 100}
    page2 = {"content": [job2], "totalFound": 2, "offset": 1, "limit": 100}
    client = SequenceStubClient([page1, page2])

    jobs = fetch_jobs(SOBI, client)

    assert [j.external_id for j in jobs] == [job1["id"], job2["id"]]
    assert len(client.requested_urls) == 2
    assert "offset=0" in client.requested_urls[0]
    assert "offset=1" in client.requested_urls[1]
