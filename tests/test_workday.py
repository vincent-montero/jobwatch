"""Tests du connecteur Workday sur fixtures réelles (aucun appel réseau)."""

from datetime import UTC, datetime

import pytest
from helpers import SequenceStubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.workday import _parse_token, fetch_jobs

SANOFI = Company(
    name="Sanofi",
    category="pharma",
    ats="workday",
    token="https://sanofi.wd3.myworkdayjobs.com/SanofiCareers",
)
BIOGEN = Company(
    name="Biogen",
    category="biotech",
    ats="workday",
    token="https://biibhr.wd3.myworkdayjobs.com/external",
)
ARGENX = Company(
    name="argenx",
    category="biotech",
    ats="workday",
    token="https://argenx.wd3.myworkdayjobs.com/External_Careers",
)


# --- Parsing du token ---


def test_parse_token_full_url() -> None:
    assert _parse_token("https://sanofi.wd3.myworkdayjobs.com/SanofiCareers") == (
        "sanofi.wd3.myworkdayjobs.com",
        "sanofi",
        "SanofiCareers",
    )


def test_parse_token_without_scheme_and_trailing_slash() -> None:
    assert _parse_token("biibhr.wd3.myworkdayjobs.com/external/") == (
        "biibhr.wd3.myworkdayjobs.com",
        "biibhr",
        "external",
    )


def test_parse_token_ignores_locale_prefix() -> None:
    """Un préfixe de locale (en-US) dans le chemin est ignoré : dernier segment = site."""
    assert _parse_token("https://takeda.wd3.myworkdayjobs.com/en-US/External")[2] == "External"


def test_parse_token_invalid() -> None:
    with pytest.raises(ValueError):
        _parse_token("https://example.com")


# --- Fetch et normalisation ---


def test_fetch_jobs_sanofi() -> None:
    """Parsing de la fixture réelle (2 offres < 20 : une seule page suffit)."""
    fixture = load_fixture("workday", "sanofi.json")
    client = SequenceStubClient([fixture])
    jobs = fetch_jobs(SANOFI, client)

    assert len(jobs) == 2
    assert client.requested_urls == [
        "https://sanofi.wd3.myworkdayjobs.com/wday/cxs/sanofi/SanofiCareers/jobs"
    ]
    assert client.requested_bodies[0] == {
        "appliedFilers": [],
        "limit": 20,
        "offset": 0,
        "searchText": "",
    }

    job = jobs[0]
    assert job.company == "Sanofi"
    assert job.ats == "workday"
    assert job.external_id == "R2883328"  # bulletFields[0]
    assert job.title == "Head of Site HSSE"
    assert job.locations == ["Verna"]
    assert job.url == "https://sanofi.wd3.myworkdayjobs.com/job/Verna/Head-of-Site-HSSE_R2883328"
    assert job.department is None  # non fourni par l'endpoint liste
    assert job.remote is None
    assert job.posted_at == datetime(2026, 12, 19, tzinfo=UTC)  # startDate


def test_startdate_absent_gives_none() -> None:
    """Biogen n'a pas de startDate : posted_at vaut None (postedOn est du texte relatif)."""
    fixture = load_fixture("workday", "biogen.json")
    client = SequenceStubClient([fixture])
    jobs = fetch_jobs(BIOGEN, client)

    assert len(jobs) == 2
    assert all(j.posted_at is None for j in jobs)
    assert jobs[0].external_id == "REQ24754"
    assert jobs[0].locations == ["Cambridge, MA"]


def test_locations_text_quirk_kept_as_is() -> None:
    """« 2 Locations » (argenx) est conservé tel quel : l'endpoint liste ne détaille pas."""
    fixture = load_fixture("workday", "argenx.json")
    client = SequenceStubClient([fixture])
    jobs = fetch_jobs(ARGENX, client)

    assert jobs[0].locations == ["2 Locations"]


def test_pagination_continues_despite_total_zero() -> None:
    """Quirk réel : « total » vaut 0 sur les pages suivantes. Le connecteur doit
    continuer tant que les pages sont pleines (20 résultats), et s'arrêter sur
    la première page partielle."""
    fixture = load_fixture("workday", "sanofi.json")
    job1, job2 = fixture["jobPostings"]
    page1 = {"total": 179, "jobPostings": [job1] * 20}  # page pleine
    page2 = {"total": 0, "jobPostings": [job2] * 20}  # page pleine, total=0 (quirk)
    page3 = {"total": 0, "jobPostings": [job1] * 5}  # page partielle -> arrêt
    client = SequenceStubClient([page1, page2, page3])

    jobs = fetch_jobs(SANOFI, client)

    assert len(jobs) == 45  # 20 + 20 + 5
    assert [b["offset"] for b in client.requested_bodies] == [0, 20, 40]
