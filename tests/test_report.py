"""Tests de la génération du rapport HTML et de l'export CSV."""

import csv
from datetime import UTC, datetime
from pathlib import Path

from jobwatch.filters import Filters
from jobwatch.models import Job, JobStatus
from jobwatch.report import CSV_COLUMNS, export_csv, generate_report, render_report
from jobwatch.storage import Storage

GENERATED_AT = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)

# Filtres de test : ne retient que les titres « data science / data scientist » à Paris.
# NB : « data science » ne matche PAS « Data Scientist » (mot entier) -> les deux entrées.
TEST_FILTERS = Filters(
    include=["data science", "data scientist"],
    exclude=[],
    europe=["paris"],
    us=["united states"],
)


def make_job(
    title: str,
    company: str = "Acme",
    status: JobStatus = "open",
    locations: list[str] | None = None,
    external_id: str = "1",
) -> Job:
    return Job(
        company=company,
        ats="greenhouse",
        external_id=external_id,
        title=title,
        locations=locations or ["Paris"],
        url=f"https://example.com/jobs/{external_id}",
        status=status,
        first_seen=GENERATED_AT,
        last_seen=GENERATED_AT,
    )


def test_render_report_structure() -> None:
    """Le HTML contient les sections, les entreprises et les liens."""
    jobs = [
        make_job("Data Scientist", company="Beta", status="new", external_id="1"),
        make_job("Data Science Lead", company="Acme", status="open", external_id="2"),
    ]
    html = render_report(jobs, total_in_db=10, generated_at=GENERATED_AT)

    assert "Nouvelles offres" in html
    assert "Offres ouvertes suivies" in html
    assert "Beta" in html and "Acme" in html
    assert 'href="https://example.com/jobs/1"' in html
    # Whitespace normalisé : le template répartit le texte sur plusieurs lignes.
    flat = " ".join(html.split())
    assert "2 offres sélectionnées sur 10 en base" in flat


def test_new_jobs_appear_before_open_jobs() -> None:
    """Les nouvelles offres sont présentées en premier."""
    jobs = [
        make_job("Open Role", status="open", external_id="1"),
        make_job("New Role", status="new", external_id="2"),
    ]
    html = render_report(jobs, total_in_db=2, generated_at=GENERATED_AT)
    assert html.index("New Role") < html.index("Open Role")


def test_html_escaping() -> None:
    """Les titres venant d'API externes sont échappés (pas d'injection HTML)."""
    jobs = [make_job("<script>alert('xss')</script>")]
    html = render_report(jobs, total_in_db=1, generated_at=GENERATED_AT)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_generate_report_end_to_end(tmp_path: Path) -> None:
    """Chaîne complète : base SQLite temporaire -> filtres -> fichier HTML."""
    db = tmp_path / "test.db"
    with Storage(db) as storage:
        run_id = storage.start_run()
        storage.save_company_jobs(
            run_id,
            "Acme",
            [
                make_job("Data Scientist", locations=["Paris"], external_id="1"),
                make_job("Data Scientist", locations=["United States"], external_id="2"),
                make_job("Account Executive", locations=["Paris"], external_id="3"),
            ],
        )
        storage.finish_run(run_id)

    output = tmp_path / "report.html"
    generate_report(output, db_path=db, filters=TEST_FILTERS)
    html = output.read_text(encoding="utf-8")

    # Seul le Data Scientist parisien passe les deux filtres.
    assert "Data Scientist" in html
    assert "Account Executive" not in html
    assert html.count("Data Scientist") == 1  # l'offre US est exclue
    flat = " ".join(html.split())
    assert "1 offre sélectionnée sur 3 en base" in flat


def test_generate_report_include_all(tmp_path: Path) -> None:
    """--all désactive les filtres : tout apparaît."""
    db = tmp_path / "test.db"
    with Storage(db) as storage:
        run_id = storage.start_run()
        storage.save_company_jobs(run_id, "Acme", [make_job("Account Executive")])
        storage.finish_run(run_id)

    output = tmp_path / "report.html"
    generate_report(output, db_path=db, filters=TEST_FILTERS, include_all=True)
    html = output.read_text(encoding="utf-8")
    assert "Account Executive" in html
    assert "sans filtre" in html


# --- Export CSV ---


def test_export_csv_roundtrip(tmp_path: Path) -> None:
    """Le CSV écrit se relit avec les mêmes valeurs."""
    job = make_job("Data Scientist", external_id="42").model_copy(
        update={
            "department": "R&D",
            "remote": True,
            "posted_at": datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        }
    )
    path = tmp_path / "jobs.csv"
    export_csv([job], path)

    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 1
    row = rows[0]
    assert list(row.keys()) == CSV_COLUMNS
    assert row["company"] == "Acme"
    assert row["external_id"] == "42"
    assert row["locations"] == "Paris"
    assert row["remote"] == "True"
    assert row["status"] == "open"
    assert row["posted_at"] == "2026-12-01T10:00:00+00:00"


def test_export_csv_none_fields_become_empty(tmp_path: Path) -> None:
    """Les champs None donnent des cellules vides (CSV n'a pas de type)."""
    job = make_job("Data Scientist")  # department, remote, posted_at = None
    path = tmp_path / "jobs.csv"
    export_csv([job], path)

    with open(path, encoding="utf-8") as f:
        (row,) = list(csv.DictReader(f))

    assert row["remote"] == ""
    assert row["department"] == ""
    assert row["posted_at"] == ""
