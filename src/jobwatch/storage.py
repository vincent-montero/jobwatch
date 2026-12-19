"""Stockage SQLite des offres et calcul du diff entre exécutions.

La base est un fichier jobwatch.db à la racine du projet (ignoré par Git) :
- table `runs` : une ligne par exécution de `fetch` ;
- table `jobs` : une ligne par offre, clé primaire (company, external_id).

Cycle de vie d'une offre :
- inconnue           -> insérée avec status 'new' ;
- connue, présente   -> status 'open', champs mis à jour, last_seen actualisé ;
- connue, absente    -> status 'closed' (closed_run_id = le run où elle a disparu) ;
- closed, réapparue  -> redevient 'open'.
"""

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from jobwatch.models import Job

DEFAULT_DB_PATH = Path(__file__).parent.parent.parent / "jobwatch.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
    company TEXT NOT NULL,
    external_id TEXT NOT NULL,
    ats TEXT NOT NULL,
    title TEXT NOT NULL,
    locations TEXT NOT NULL,   -- tableau JSON, ex. '["Paris", "Lyon"]'
    url TEXT NOT NULL,
    department TEXT,
    remote INTEGER,            -- 0/1/NULL : SQLite n'a pas de type booléen
    posted_at TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    status TEXT NOT NULL,
    closed_run_id INTEGER,     -- le run où l'offre a été vue disparaître
    PRIMARY KEY (company, external_id)
);
"""


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class CompanyDiff:
    """Le diff d'une entreprise lors d'un run : offres nouvelles et disparues."""

    new: list[Job] = field(default_factory=list)
    closed: list[Job] = field(default_factory=list)


class Storage:
    """Accès à la base SQLite. S'utilise en context manager : `with Storage() as s:`"""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row  # les lignes se lisent par nom de colonne
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    # --- runs (exécutions de fetch) ---

    def start_run(self) -> int:
        """Enregistre le début d'une collecte et renvoie son identifiant."""
        cursor = self._conn.execute("INSERT INTO runs (started_at) VALUES (?)", (_now_iso(),))
        self._conn.commit()
        return int(cursor.lastrowid)

    def finish_run(self, run_id: int) -> None:
        self._conn.execute(
            "UPDATE runs SET finished_at = ? WHERE id = ?", (_now_iso(), run_id)
        )
        self._conn.commit()

    # --- jobs ---

    def save_company_jobs(self, run_id: int, company: str, jobs: list[Job]) -> CompanyDiff:
        """Enregistre les offres vues pour une entreprise et calcule le diff.

        ATTENTION : n'appeler cette méthode que si le fetch de l'entreprise a
        réussi. Si le fetch échoue, on ne sait pas si les offres ont disparu :
        on ne touche à rien, elles restent 'open'.
        """
        now_dt = datetime.now(UTC)
        now = now_dt.isoformat()
        diff = CompanyDiff()
        seen_ids: set[str] = set()

        for job in jobs:
            seen_ids.add(job.external_id)
            row = self._find_job(company, job.external_id)
            if row is None:
                self._conn.execute(
                    """
                    INSERT INTO jobs (company, external_id, ats, title, locations, url,
                                      department, remote, posted_at, first_seen, last_seen, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new')
                    """,
                    (
                        company,
                        job.external_id,
                        job.ats,
                        job.title,
                        json.dumps(job.locations, ensure_ascii=False),
                        job.url,
                        job.department,
                        int(job.remote) if job.remote is not None else None,
                        job.posted_at.isoformat() if job.posted_at else None,
                        now,
                        now,
                    ),
                )
                # model_copy ne revalide pas : on passe de vrais objets datetime.
                diff.new.append(
                    job.model_copy(
                        update={"status": "new", "first_seen": now_dt, "last_seen": now_dt}
                    )
                )
            else:
                self._conn.execute(
                    """
                    UPDATE jobs SET ats = ?, title = ?, locations = ?, url = ?, department = ?,
                                    remote = ?, posted_at = ?, last_seen = ?,
                                    status = 'open', closed_run_id = NULL
                    WHERE company = ? AND external_id = ?
                    """,
                    (
                        job.ats,
                        job.title,
                        json.dumps(job.locations, ensure_ascii=False),
                        job.url,
                        job.department,
                        int(job.remote) if job.remote is not None else None,
                        job.posted_at.isoformat() if job.posted_at else None,
                        now,
                        company,
                        job.external_id,
                    ),
                )

        diff.closed = self._close_missing(run_id, company, seen_ids)
        self._conn.commit()
        return diff

    def _close_missing(self, run_id: int, company: str, seen_ids: set[str]) -> list[Job]:
        """Passe à 'closed' les offres new/open de l'entreprise absentes de ce run."""
        rows = self._conn.execute(
            "SELECT * FROM jobs WHERE company = ? AND status IN ('new', 'open')", (company,)
        ).fetchall()
        closed: list[Job] = []
        for row in rows:
            if row["external_id"] not in seen_ids:
                self._conn.execute(
                    """
                    UPDATE jobs SET status = 'closed', closed_run_id = ?
                    WHERE company = ? AND external_id = ?
                    """,
                    (run_id, company, row["external_id"]),
                )
                job = self._row_to_job(row)
                closed.append(job.model_copy(update={"status": "closed"}))
        return closed

    def get_jobs(self, status: str | None = None) -> list[Job]:
        """Toutes les offres de la base, éventuellement filtrées par status."""
        query = "SELECT * FROM jobs"
        params: tuple[str, ...] = ()
        if status is not None:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY company, title"
        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_job(row) for row in rows]

    def _find_job(self, company: str, external_id: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM jobs WHERE company = ? AND external_id = ?", (company, external_id)
        ).fetchone()

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> Job:
        """Reconstruit un Job pydantic depuis une ligne SQLite."""
        return Job(
            company=row["company"],
            ats=row["ats"],
            external_id=row["external_id"],
            title=row["title"],
            locations=json.loads(row["locations"]),
            url=row["url"],
            department=row["department"],
            remote=bool(row["remote"]) if row["remote"] is not None else None,
            posted_at=datetime.fromisoformat(row["posted_at"]) if row["posted_at"] else None,
            first_seen=datetime.fromisoformat(row["first_seen"]),
            last_seen=datetime.fromisoformat(row["last_seen"]),
            status=row["status"],
        )
