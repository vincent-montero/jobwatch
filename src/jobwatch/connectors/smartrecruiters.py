"""Connecteur SmartRecruiters.

API publique documentée (Posting API, accès public sans authentification) :
GET https://api.smartrecruiters.com/v1/companies/{id}/postings?limit=100&offset=0
Pagination par offset/limit, avec totalFound dans la réponse.

Note (vérifié le 2026-12-19) : le robots.txt de api.smartrecruiters.com contient
« User-agent: * Disallow: / », mais la documentation officielle SmartRecruiters
désigne cet endpoint comme public par design (sans auth, pour distribuer les
offres publiées). Choix validé par l'utilisateur : on utilise cette API.
"""

from typing import Any

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

API_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings"
PUBLIC_URL = "https://jobs.smartrecruiters.com/{token}/{id}"
PAGE_LIMIT = 100


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère toutes les offres (toutes les pages) et les normalise en Job."""
    jobs: list[Job] = []
    offset = 0
    while True:
        url = f"{API_URL.format(token=company.token)}?limit={PAGE_LIMIT}&offset={offset}"
        data = client.get(url).json()
        content = data.get("content") or []
        jobs.extend(_to_job(company, raw) for raw in content)
        offset += len(content)
        # On s'arrête à la dernière page, ou sur une page vide (défensif :
        # évite une boucle infinie si totalFound est incohérent).
        if not content or offset >= data.get("totalFound", 0):
            break
    return jobs


def _to_job(company: Company, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute SmartRecruiters en Job normalisé."""
    location = raw.get("location") or {}
    department = (raw.get("department") or {}).get("label") or (
        (raw.get("function") or {}).get("label")
    )
    return Job(
        company=company.name,
        ats="smartrecruiters",
        external_id=str(raw["id"]),
        title=raw["name"].strip(),
        locations=_extract_locations(location),
        url=PUBLIC_URL.format(token=company.token, id=raw["id"]),
        department=department,
        remote=_extract_remote(location),
        posted_at=raw.get("releasedDate"),
    )


def _extract_locations(location: dict[str, Any]) -> list[str]:
    """Une offre SmartRecruiters a un lieu unique (fullLocation, ou ville/région/pays)."""
    full = (location.get("fullLocation") or "").strip()
    if full:
        return [full]
    parts = [location.get("city"), location.get("region"), location.get("country")]
    name = ", ".join(p.strip() for p in parts if p and p.strip())
    return [name] if name else []


def _extract_remote(location: dict[str, Any]) -> bool | None:
    """location.remote / location.hybrid sont des booléens explicites.

    hybrid -> None : ni full remote ni full présentiel ; le filtre de la
    phase 5 pourra affiner (1-2 jours de présentiel acceptés).
    """
    if not location:
        return None
    if location.get("remote"):
        return True
    if location.get("hybrid"):
        return None
    return False
