"""Connecteur Workday.

Endpoint NON documenté, utilisé par le frontend des sites myworkdayjobs.com
(vérifié le 2026-12-19 sur 4 tenants) :

    POST https://{host}/wday/cxs/{tenant}/{site}/jobs
    Corps : {"appliedFilers": [], "limit": 20, "offset": 0, "searchText": ""}
    Réponse : {"total": N, "jobPostings": [...], "facets": [...], ...}

Le token de companies.yaml est l'URL de base du site, ex.
« https://sanofi.wd3.myworkdayjobs.com/SanofiCareers » : le connecteur en dérive
host, tenant (1er label du sous-domaine) et site (dernier segment du chemin,
les préfixes de locale type « en-US » sont ignorés).

Particularités constatées :
- limit plafonné à 20 par page (400 au-delà) ; pagination offset/limit ;
- le champ « total » de la réponse vaut 0 sur les pages suivantes (constaté le
  2026-12-19) : la terminaison repose sur « moins de 20 résultats sur une page »,
  pas sur total ;
- startDate parfois absent et postedOn = texte relatif (« Posted Today ») :
  posted_at vaut startDate si présent, sinon None (amélioration possible :
  parser le texte relatif) ;
- locationsText aux formats variables (« Verna », « US - Wilmington - DE »,
  « 2 Locations » sans détail) : conservé tel quel, à affiner dans les filtres ;
- bulletFields[0] = identifiant de réquisition (formats variables : R2883328,
  REQ24754, REQ-4815...) ;
- department et remote ne sont pas fournis par l'endpoint liste : None ;
- WAF avec rate limiting agressif (429) et pages de maintenance possibles :
  le HttpClient gère le backoff, la CLI isole les erreurs par entreprise.

Bug corrigé le 2026-12-20 : externalPath ne contient pas le segment site.
L'URL publique d'une offre est https://{host}/{site}/job/... et non
https://{host}/job/... — sans {site}, tous les liens retournaient 404.
"""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

PAGE_LIMIT = 20  # maximum accepté par l'API (400 au-delà)


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère toutes les offres (toutes les pages) et les normalise en Job."""
    host, tenant, site = _parse_token(company.token)
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    jobs: list[Job] = []
    offset = 0
    while True:
        body = {
            "appliedFilers": [],
            "limit": PAGE_LIMIT,
            "offset": offset,
            "searchText": "",
        }
        data = client.post(url, json=body).json()
        postings = data.get("jobPostings") or []
        jobs.extend(_to_job(company, host, site, raw) for raw in postings)
        # Dernière page : moins de PAGE_LIMIT résultats (ou page vide).
        # NB : ne pas se fier au champ « total » pour terminer — constaté sur
        # l'API réelle le 2026-12-19 : il vaut 0 sur les pages suivantes.
        if len(postings) < PAGE_LIMIT:
            break
        offset += len(postings)
    return jobs


def _parse_token(token: str) -> tuple[str, str, str]:
    """Extrait (host, tenant, site) de l'URL de base d'un site Workday.

    Ex. « https://sanofi.wd3.myworkdayjobs.com/SanofiCareers »
    -> (« sanofi.wd3.myworkdayjobs.com », « sanofi », « SanofiCareers »).
    """
    parsed = urlparse(token if token.startswith("http") else f"https://{token}")
    host = parsed.netloc
    tenant = host.split(".")[0]
    site = parsed.path.rstrip("/").split("/")[-1]
    if not host or not tenant or not site:
        raise ValueError(f"Token Workday invalide : {token!r}")
    return host, tenant, site


def _to_job(company: Company, host: str, site: str, raw: dict[str, Any]) -> Job:
    """Traduit une offre brute Workday en Job normalisé.

    L'URL publique d'une offre Workday inclut le segment site :
    https://{host}/{site}/job/{location}/{title}_{req_id}
    Or externalPath ne contient QUE /job/{location}/{title}_{req_id} (sans le site).
    Bug corrigé le 2026-12-20 : l'URL était construite sans {site}, d'où des
    liens morts (404) pour toutes les offres Workday.
    """
    external_path = raw.get("externalPath") or ""
    bullet_fields = raw.get("bulletFields") or []
    # Identifiant de réquisition : bulletFields[0], sinon suffixe de externalPath.
    external_id = (
        str(bullet_fields[0]) if bullet_fields else external_path.rstrip("/").split("_")[-1]
    )
    return Job(
        company=company.name,
        ats="workday",
        external_id=external_id,
        title=(raw.get("title") or "").strip(),
        locations=_extract_locations(raw.get("locationsText")),
        url=f"https://{host}/{site}{external_path}",
        department=None,  # non fourni par l'endpoint liste
        remote=None,  # non fourni ; les filtres déduisent des lieux
        posted_at=_parse_date(raw.get("startDate")),
    )


def _extract_locations(locations_text: str | None) -> list[str]:
    """locationsText est une chaîne unique aux formats variables.

    Conservée telle quelle (ex. « 2 Locations » reste « 2 Locations » :
    l'endpoint liste ne donne pas le détail, voir la page de l'offre).
    """
    text = (locations_text or "").strip()
    return [text] if text else []


def _parse_date(value: str | None) -> datetime | None:
    """Parse une date ISO (éventuellement sans heure) en datetime UTC."""
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
