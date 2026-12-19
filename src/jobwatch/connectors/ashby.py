"""Connecteur Ashby.

API publique : GET https://api.ashbyhq.com/posting-api/job-board/{token}
Documentation : https://developers.ashbyhq.com/reference/postingapi
"""

from typing import Any

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

API_URL = "https://api.ashbyhq.com/posting-api/job-board/{token}"


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère les offres d'une entreprise Ashby et les normalise en Job."""
    response = client.get(API_URL.format(token=company.token))
    data = response.json()
    return [_to_job(company, raw) for raw in data["jobs"]]


def _to_job(company: Company, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute Ashby en Job normalisé."""
    department = (raw.get("department") or "").strip()
    return Job(
        company=company.name,
        ats="ashby",
        external_id=raw["id"],
        title=raw["title"].strip(),
        locations=_extract_locations(raw),
        url=raw["jobUrl"],
        department=department or None,
        remote=raw.get("isRemote"),
        posted_at=raw.get("publishedAt"),
    )


def _extract_locations(raw: dict[str, Any]) -> list[str]:
    """Lieu principal + lieux secondaires (parfois "Remote" y figure)."""
    locations: list[str] = []
    main = (raw.get("location") or "").strip()
    if main:
        locations.append(main)
    for secondary in raw.get("secondaryLocations") or []:
        loc = (secondary.get("location") or "").strip()
        if loc and loc not in locations:
            locations.append(loc)
    return locations
