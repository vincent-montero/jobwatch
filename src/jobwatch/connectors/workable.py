"""Connecteur Workable.

Endpoint NON documenté, utilisé par le frontend de apply.workable.com
(rétro-ingénieré depuis son bundle JavaScript le 2026-12-19) :

    POST https://apply.workable.com/api/v3/accounts/{slug}/jobs
    Corps page 1 : {"query": ""}
    Corps pages suivantes : {"query": "", "token": <curseur nextPage>}
    Réponse : {"results": [...], "total": N, "nextPage": "<curseur>"}
    (nextPage absent à la dernière page ; 10 résultats par page)

Le corps est validé par l'API : toute clé inconnue est refusée (« Not allowed »).
Fragile par nature (endpoint interne) : à surveiller, comme Workday en phase 6.
"""

from typing import Any

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

API_URL = "https://apply.workable.com/api/v3/accounts/{token}/jobs"
PUBLIC_URL = "https://apply.workable.com/{token}/j/{shortcode}"


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère toutes les offres (pagination par curseur) et les normalise."""
    jobs: list[Job] = []
    body: dict[str, Any] = {"query": ""}
    while True:
        data = client.post(API_URL.format(token=company.token), json=body).json()
        jobs.extend(_to_job(company, raw) for raw in data.get("results") or [])
        next_page = data.get("nextPage")
        if not next_page:
            break
        body = {"query": "", "token": next_page}
    return jobs


def _to_job(company: Company, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute Workable en Job normalisé."""
    departments = raw.get("department") or []
    return Job(
        company=company.name,
        ats="workable",
        external_id=raw["shortcode"],
        title=raw["title"].strip(),
        locations=_extract_locations(raw),
        url=PUBLIC_URL.format(token=company.token, shortcode=raw["shortcode"]),
        department=", ".join(departments) if departments else None,
        remote=_extract_remote(raw),
        posted_at=raw.get("published"),
    )


def _extract_locations(raw: dict[str, Any]) -> list[str]:
    """Compose « ville, région, pays » pour chaque entrée de locations."""
    locations: list[str] = []
    for loc in raw.get("locations") or []:
        parts = [loc.get("city"), loc.get("region"), loc.get("country")]
        name = ", ".join(p.strip() for p in parts if p and p.strip())
        if name and name not in locations:
            locations.append(name)
    return locations


def _extract_remote(raw: dict[str, Any]) -> bool | None:
    """workplace vaut "remote", "on_site" ou "hybrid" (constaté sur boards réels).

    hybrid -> None : ni full remote ni full présentiel ; affiné en phase 5.
    Repli sur le booléen raw["remote"] si workplace est absent ou inconnu.
    """
    workplace = (raw.get("workplace") or "").lower()
    if workplace == "remote":
        return True
    if workplace in ("on_site", "onsite", "on-site"):
        return False
    if workplace == "hybrid":
        return None
    return raw.get("remote")
