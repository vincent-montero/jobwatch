"""Tests de l'export CSV."""

import csv
from datetime import UTC, datetime
from pathlib import Path

from jobwatch.models import Job
from jobwatch.report import CSV_COLUMNS, export_csv


def make_job(**overrides) -> Job:
    base = {
        "company": "Acme",
        "ats": "greenhouse",
        "external_id": "42",
        "title": "Scientist",
        "locations": ["Paris", "Lyon"],
        "url": "https://example.com/jobs/42",
        "department": "R&D",
        "remote": True,
        "posted_at": datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        "first_seen": datetime(2026, 12, 19, 9, 0, tzinfo=UTC),
        "last_seen": datetime(2026, 12, 19, 9, 0, tzinfo=UTC),
        "status": "new",
    }
    base.update(overrides)
    return Job(**base)


def test_export_csv_roundtrip(tmp_path: Path) -> None:
    """Le CSV écrit se relit avec les mêmes valeurs."""
    path = tmp_path / "jobs.csv"
    export_csv([make_job()], path)

    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 1
    row = rows[0]
    assert list(row.keys()) == CSV_COLUMNS
    assert row["company"] == "Acme"
    assert row["locations"] == "Paris; Lyon"  # liste join en une seule cellule
    assert row["remote"] == "True"
    assert row["status"] == "new"
    assert row["posted_at"] == "2026-12-01T10:00:00+00:00"


def test_export_csv_none_fields_become_empty(tmp_path: Path) -> None:
    """Les champs None (remote inconnu, pas de department...) donnent des cellules vides."""
    path = tmp_path / "jobs.csv"
    export_csv([make_job(remote=None, department=None, posted_at=None)], path)

    with open(path, encoding="utf-8") as f:
        (row,) = list(csv.DictReader(f))

    assert row["remote"] == ""
    assert row["department"] == ""
    assert row["posted_at"] == ""
