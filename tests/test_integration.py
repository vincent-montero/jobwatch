"""Test d'intégration de toute la chaîne, sans réseau :
fixture JSON -> connecteur -> stockage SQLite (3 runs) -> export CSV."""

import csv
from pathlib import Path

from helpers import StubClient, load_fixture

from jobwatch.config import Company
from jobwatch.connectors.greenhouse import fetch_jobs
from jobwatch.report import export_csv
from jobwatch.storage import Storage

BIOPTIMUS = Company(name="Bioptimus", category="biotech", ats="greenhouse", token="bioptimus8")


def test_full_chain(tmp_path: Path) -> None:
    # 1. Le connecteur traduit la fixture réelle en Jobs normalisés.
    jobs = fetch_jobs(BIOPTIMUS, StubClient(load_fixture("greenhouse", "bioptimus8.json")))
    assert len(jobs) == 2

    db = tmp_path / "test.db"
    csv_path = tmp_path / "jobs.csv"
    with Storage(db) as storage:
        # 2. Premier run : les deux offres sont nouvelles.
        run1 = storage.start_run()
        diff = storage.save_company_jobs(run1, "Bioptimus", jobs)
        assert [j.external_id for j in diff.new] == [j.external_id for j in jobs]
        assert diff.closed == []

        # 3. Deuxième run identique : plus rien de nouveau, rien de disparu.
        run2 = storage.start_run()
        diff = storage.save_company_jobs(run2, "Bioptimus", jobs)
        assert diff.new == []
        assert diff.closed == []

        # 4. Troisième run avec une seule offre : l'autre est déclarée disparue.
        run3 = storage.start_run()
        diff = storage.save_company_jobs(run3, "Bioptimus", jobs[:1])
        assert [j.external_id for j in diff.closed] == [jobs[1].external_id]

        # 5. Export CSV de toutes les offres.
        export_csv(storage.get_jobs(), csv_path)

    # 6. Le CSV relu reflète l'historique : une ouverte, une fermée.
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    statuses = {row["external_id"]: row["status"] for row in rows}
    assert statuses == {jobs[0].external_id: "open", jobs[1].external_id: "closed"}
