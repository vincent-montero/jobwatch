"""Serveur web local : interface de visualisation des offres.

Lance avec : uv run jobwatch serve
Puis ouvre http://localhost:8000 dans le navigateur.

Architecture :
- GET /              -> sert la page HTML (templates/index.html)
- GET /api/jobs      -> renvoie les offres en JSON, avec filtres optionnels
- GET /api/companies -> liste des entreprises présentes en base
- GET /api/locations -> liste des lieux distincts (pour le filtre localisation)

Le frontend (HTML/JS vanilla) appelle /api/jobs à chaque changement de filtre
et met à jour le tableau sans recharger la page.
"""

from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from jobwatch.config import load_companies
from jobwatch.filters import load_filters, select_jobs
from jobwatch.storage import DEFAULT_DB_PATH, Storage

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

app = FastAPI(title="jobwatch", description="Veille offres emploi pharma/biotech")


def _company_categories() -> dict[str, str]:
    """Mapping nom d'entreprise -> catégorie (pharma/biotech/tech).

    La catégorie vient de companies.yaml, pas de la base SQLite :
    on joint les deux sources à la lecture.
    """
    return {c.name: c.category for c in load_companies()}


@app.get("/")
def index() -> FileResponse:
    """Sert la page unique de l'interface."""
    return FileResponse(TEMPLATES_DIR / "index.html")


@app.get("/api/jobs")
def get_jobs(
    status: str | None = Query(default=None, description="new, open, closed — absent = tous"),
    company: str | None = Query(
        default=None, description="Filtre par nom d'entreprise (sous-chaîne)"
    ),
    q: str | None = Query(default=None, description="Recherche texte dans titre + department"),
    view: str = Query(default="filtered", description="filtered (filters.yaml) ou all"),
    remote: str | None = Query(
        default=None, description="true (remote), false (sur site), null (hybride/inconnu)"
    ),
    category: str | None = Query(
        default=None, description="pharma, biotech, tech — absent = toutes"
    ),
    location: str | None = Query(
        default=None, description="Sous-chaîne recherchée dans les lieux (ex. 'Paris')"
    ),
) -> dict:
    """Renvoie les offres en JSON selon les filtres demandés.

    Les filtres s'appliquent dans cet ordre :
    1. view=filtered -> select_jobs (filters.yaml : mots-clés + localisation)
    2. status        -> new / open / closed
    3. company       -> sous-chaîne insensible à la casse sur le nom
    4. category      -> pharma / biotech / tech (jointure avec companies.yaml)
    5. remote        -> true / false / null
    6. location      -> sous-chaîne insensible à la casse dans les lieux
    7. q             -> sous-chaîne insensible à la casse sur titre + department
    """
    with Storage(DEFAULT_DB_PATH) as storage:
        all_jobs = storage.get_jobs()

    categories = _company_categories()

    # 1. Filtres métier (filters.yaml)
    if view == "filtered":
        jobs = select_jobs(all_jobs, load_filters())
    else:
        jobs = all_jobs

    # 2. Status
    if status is not None:
        jobs = [j for j in jobs if j.status == status]

    # 3. Entreprise (sous-chaîne, insensible à la casse)
    if company:
        needle = company.lower()
        jobs = [j for j in jobs if needle in j.company.lower()]

    # 4. Catégorie (pharma / biotech / tech)
    if category:
        jobs = [j for j in jobs if categories.get(j.company) == category]

    # 5. Remote (true / false / null)
    if remote is not None:
        if remote == "true":
            jobs = [j for j in jobs if j.remote is True]
        elif remote == "false":
            jobs = [j for j in jobs if j.remote is False]
        elif remote == "null":
            jobs = [j for j in jobs if j.remote is None]

    # 6. Localisation (sous-chaîne dans les lieux)
    if location:
        needle = location.lower()
        jobs = [
            j for j in jobs if any(needle in loc.lower() for loc in j.locations)
        ]

    # 7. Recherche texte libre
    if q:
        needle = q.lower()
        jobs = [
            j
            for j in jobs
            if needle in j.title.lower() or needle in (j.department or "").lower()
        ]

    # Statistiques globales (avant filtrage status/company/q, après view)
    if view == "filtered":
        base = select_jobs(all_jobs, load_filters())
    else:
        base = all_jobs

    return {
        "total_in_db": len(all_jobs),
        "total_in_view": len(base),
        "displayed": len(jobs),
        "count_new": sum(1 for j in base if j.status == "new"),
        "count_open": sum(1 for j in base if j.status == "open"),
        "jobs": [
            {
                "company": j.company,
                "title": j.title,
                "locations": j.locations,
                "url": j.url,
                "department": j.department,
                "remote": j.remote,
                "category": categories.get(j.company),
                "posted_at": j.posted_at.isoformat() if j.posted_at else None,
                "first_seen": j.first_seen.isoformat() if j.first_seen else None,
                "status": j.status,
            }
            for j in jobs
        ],
    }


@app.get("/api/companies")
def get_companies() -> list[str]:
    """Liste des entreprises présentes en base (pour le dropdown de filtre)."""
    with Storage(DEFAULT_DB_PATH) as storage:
        jobs = storage.get_jobs()
    return sorted({j.company for j in jobs})


@app.get("/api/locations")
def get_locations() -> list[str]:
    """Liste des lieux distincts présents en base (pour le dropdown de filtre).

    Les lieux sont stockés en JSON dans SQLite ; on les extrait et déduplique.
    """
    with Storage(DEFAULT_DB_PATH) as storage:
        jobs = storage.get_jobs()
    locations: set[str] = set()
    for job in jobs:
        locations.update(job.locations)
    return sorted(locations)


@app.get("/api/categories")
def get_categories() -> list[str]:
    """Liste des catégories distinctes (pharma, biotech, tech…)."""
    return sorted(set(_company_categories().values()))
