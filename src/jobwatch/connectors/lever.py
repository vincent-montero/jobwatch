"""Connecteur Lever.

API publique : GET https://api.lever.co/v0/postings/{slug}?mode=json
Une instance UE existe (api.eu.lever.co) mais les boards ciblés ici sont sur
l'instance US (vérifié le 2026-12-19).

Particularités (constatées sur réponses réelles) :
- la réponse est une LISTE JSON nue, sans pagination (toutes les offres en un appel) ;
- createdAt est un timestamp Unix EN MILLISECONDES ;
- workplaceType vaut "remote", "onsite" ou "hybrid" ;
- les descriptions HTML sont incluses, ce qui alourdit les gros boards.
"""

from datetime import UTC, datetime
from typing import Any

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

API_URL = "https://api.lever.co/v0/postings/{token}?mode=json"


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère les offres d'une entreprise Lever et les normalise en Job.

    Renvoie une liste vide si le board n'a aucune offre active (cas réel Aqemia).
    """
    response = client.get(API_URL.format(token=company.token))
    data = response.json()
    return [_to_job(company, raw) for raw in data]


def _to_job(company: Company, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute Lever en Job normalisé."""
    categories = raw.get("categories") or {}
    return Job(
        company=company.name,
        ats="lever",
        external_id=raw["id"],
        title=raw["text"].strip(),
        locations=_extract_locations(categories),
        url=raw["hostedUrl"],
        department=_extract_department(categories),
        remote=_extract_remote(raw.get("workplaceType")),
        posted_at=_extract_posted_at(raw.get("createdAt")),
    )


def _extract_locations(categories: dict[str, Any]) -> list[str]:
    """allLocations est une liste ; à défaut, location est une chaîne unique."""
    all_locations = categories.get("allLocations") or []
    if all_locations:
        return [loc.strip() for loc in all_locations if loc and loc.strip()]
    location = (categories.get("location") or "").strip()
    return [location] if location else []


def _extract_department(categories: dict[str, Any]) -> str | None:
    """team est le champ le plus fréquent ; certains boards ont department."""
    for key in ("team", "department"):
        value = (categories.get(key) or "").strip()
        if value:
            return value
    return None


def _extract_remote(workplace_type: str | None) -> bool | None:
    """Convertit workplaceType en booléen.

    "remote" -> True, "onsite"/"on-site" -> False.
    "hybrid" -> None : ni full remote ni full présentiel ; le filtre de la
    phase 5 pourra affiner (1-2 jours de présentiel acceptés par l'utilisateur).
    """
    if workplace_type is None:
        return None
    wt = workplace_type.lower()
    if wt == "remote":
        return True
    if wt in ("onsite", "on-site"):
        return False
    return None  # hybrid ou valeur inconnue


def _extract_posted_at(created_at: int | None) -> datetime | None:
    """createdAt est un timestamp Unix EN MILLISECONDES."""
    if created_at is None:
        return None
    return datetime.fromtimestamp(created_at / 1000, tz=UTC)
