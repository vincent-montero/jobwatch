"""Export des offres au format CSV."""

import csv
from pathlib import Path

from jobwatch.models import Job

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
