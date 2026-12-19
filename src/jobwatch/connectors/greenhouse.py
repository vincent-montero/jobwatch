"""Connecteur Greenhouse.

API publique : GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs
Une seule instance d'API sert les boards US et UE (boards-api.eu.greenhouse.io
n'existe pas — vérifié le 2026-12-19).

On ne demande pas ?content=true : les descriptions HTML alourdiraient les
réponses (11 Mo pour Anthropic) ; les métadonnées suffisent pour l'instant.
"""

from typing import Any

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

API_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère les offres d'une entreprise Greenhouse et les normalise en Job."""
    response = client.get(API_URL.format(token=company.token))
    data = response.json()
    return [_to_job(company, raw) for raw in data["jobs"]]


def _to_job(company: Company, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute Greenhouse en Job normalisé."""
    return Job(
        company=company.name,
        ats="greenhouse",
        external_id=str(raw["id"]),
        title=raw["title"].strip(),
        locations=_extract_locations(raw),
        url=raw["absolute_url"],
        department=_extract_department(raw),
        remote=_extract_remote(raw),
        posted_at=raw.get("first_published"),
    )


def _extract_locations(raw: dict[str, Any]) -> list[str]:
    """Extrait les lieux d'une offre Greenhouse.

    location.name mélange plusieurs lieux séparés par ';' et parfois un suffixe
    après '|' (ex. "New York City, NY; San Francisco, CA | New York City, NY").
    Heuristique : on découpe sur ';' et '|', on nettoie, on déduplique.
    Si location est absent, on replie sur les noms d'offices.
    """
    name = (raw.get("location") or {}).get("name")
    if name:
        locations: list[str] = []
        for part in name.replace("|", ";").split(";"):
            part = part.strip()
            if part and part not in locations:
                locations.append(part)
        return locations
    return [office["name"] for office in raw.get("offices") or []]


def _extract_department(raw: dict[str, Any]) -> str | None:
    """Premier département de la liste (Greenhouse en fournit plusieurs)."""
    departments = raw.get("departments") or []
    if not departments:
        return None
    return departments[0]["name"].strip()


def _extract_remote(raw: dict[str, Any]) -> bool | None:
    """Déduit le télétravail des metadata (champs personnalisés Greenhouse).

    Best-effort : les noms de champs varient selon les entreprises
    (ex. "Location Type" chez Anthropic). None si rien ne permet de conclure.
    """
    for item in raw.get("metadata") or []:
        value = str(item.get("value") or "").lower()
        if "remote" in value:
            return True
        if "on-site" in value or "onsite" in value:
            return False
    return None
