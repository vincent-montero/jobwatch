"""Génération du rapport HTML statique (Jinja2) et export CSV."""

import csv
from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from jobwatch.filters import Filters, load_filters, select_jobs
from jobwatch.models import Job
from jobwatch.storage import DEFAULT_DB_PATH, Storage

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

CSV_COLUMNS = [
    "company",
    "ats",
    "external_id",
    "title",
    "locations",
    "remote",
    "department",
    "url",
    "posted_at",
    "first_seen",
    "last_seen",
    "status",
]


def export_csv(jobs: list[Job], path: str | Path) -> None:
    """Écrit les offres dans un fichier CSV (une ligne par offre, en-tête inclus)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for job in jobs:
            writer.writerow(
                {
                    "company": job.company,
                    "ats": job.ats,
                    "external_id": job.external_id,
                    "title": job.title,
                    "locations": "; ".join(job.locations),
                    # CSV n'a pas de type : None devient une chaîne vide.
                    "remote": "" if job.remote is None else job.remote,
                    "department": job.department or "",
                    "url": job.url,
                    "posted_at": job.posted_at.isoformat() if job.posted_at else "",
                    "first_seen": job.first_seen.isoformat() if job.first_seen else "",
                    "last_seen": job.last_seen.isoformat() if job.last_seen else "",
                    "status": job.status or "",
                }
            )


def _group_by_company(jobs: list[Job]) -> dict[str, list[Job]]:
    """Regroupe les offres par entreprise (ordre alphabétique)."""
    groups: dict[str, list[Job]] = {}
    for job in jobs:
        groups.setdefault(job.company, []).append(job)
    return dict(sorted(groups.items()))


def render_report(
    jobs: list[Job],
    total_in_db: int,
    generated_at: datetime,
    include_all: bool = False,
) -> str:
    """Rend le HTML du rapport à partir des offres sélectionnées.

    Les nouvelles offres (status « new ») sont présentées en premier,
    puis les offres ouvertes, dans les deux cas regroupées par entreprise.
    """
    env = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        # Auto-échappement HTML : les titres/lieux viennent d'API externes,
        # on ne leur fait pas confiance (protection contre l'injection HTML).
        autoescape=select_autoescape(["html", "j2"]),
    )
    template = env.get_template("report.html.j2")

    new_jobs = [j for j in jobs if j.status == "new"]
    open_jobs = [j for j in jobs if j.status != "new"]
    return template.render(
        generated_at=generated_at,
        total_in_db=total_in_db,
        selected_count=len(jobs),
        include_all=include_all,
        new_groups=_group_by_company(new_jobs),
        new_count=len(new_jobs),
        open_groups=_group_by_company(open_jobs),
        open_count=len(open_jobs),
    )


def generate_report(
    output: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
    filters: Filters | None = None,
    include_all: bool = False,
) -> Path:
    """Génère le rapport HTML depuis la base SQLite et l'écrit dans `output`.

    Par défaut les filtres de filters.yaml sont appliqués (lecture) ;
    include_all=True désactive le filtrage.
    """
    with Storage(db_path) as storage:
        all_jobs = storage.get_jobs()
    if include_all:
        selected = all_jobs
    else:
        selected = select_jobs(all_jobs, filters or load_filters())
    html = render_report(
        selected,
        total_in_db=len(all_jobs),
        generated_at=datetime.now(UTC),
        include_all=include_all,
    )
    output = Path(output)
    output.write_text(html, encoding="utf-8")
    return output
