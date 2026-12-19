"""Tests du stockage SQLite et du diff entre exécutions (base temporaire)."""

from pathlib import Path

import pytest

from jobwatch.models import Job
from jobwatch.storage import Storage


def make_job(external_id: str, title: str = "Test Job", company: str = "Acme") -> Job:
    return Job(
        company=company,
        ats="greenhouse",
        external_id=external_id,
        title=title,
        locations=["Paris"],
        url=f"https://example.com/jobs/{external_id}",
    )


@pytest.fixture
def storage(tmp_path: Path):
    with Storage(tmp_path / "test.db") as s:
        yield s


def test_new_jobs_are_flagged_new(storage: Storage) -> None:
    run_id = storage.start_run()
    diff = storage.save_company_jobs(run_id, "Acme", [make_job("1"), make_job("2")])

    assert [j.external_id for j in diff.new] == ["1", "2"]
    assert diff.closed == []
    jobs = storage.get_jobs()
    assert all(j.status == "new" for j in jobs)
    assert all(j.first_seen is not None and j.last_seen is not None for j in jobs)


def test_existing_jobs_become_open(storage: Storage) -> None:
    run1 = storage.start_run()
    storage.save_company_jobs(run1, "Acme", [make_job("1")])

    run2 = storage.start_run()
    diff = storage.save_company_jobs(run2, "Acme", [make_job("1"), make_job("2")])

    assert [j.external_id for j in diff.new] == ["2"]
    statuses = {j.external_id: j.status for j in storage.get_jobs()}
    assert statuses == {"1": "open", "2": "new"}


def test_missing_jobs_are_closed(storage: Storage) -> None:
    run1 = storage.start_run()
    storage.save_company_jobs(run1, "Acme", [make_job("1"), make_job("2")])

    run2 = storage.start_run()
    diff = storage.save_company_jobs(run2, "Acme", [make_job("1")])

    assert [j.external_id for j in diff.closed] == ["2"]
    statuses = {j.external_id: j.status for j in storage.get_jobs()}
    assert statuses == {"1": "open", "2": "closed"}


def test_reappearing_job_reopens(storage: Storage) -> None:
    run1 = storage.start_run()
    storage.save_company_jobs(run1, "Acme", [make_job("1")])
    run2 = storage.start_run()
    storage.save_company_jobs(run2, "Acme", [])  # l'offre disparaît
    run3 = storage.start_run()
    storage.save_company_jobs(run3, "Acme", [make_job("1")])  # elle réapparaît

    (job,) = storage.get_jobs()
    assert job.status == "open"


def test_no_duplicate_and_fields_updated(storage: Storage) -> None:
    """Même (company, external_id) : pas de doublon, les champs sont mis à jour."""
    run1 = storage.start_run()
    storage.save_company_jobs(run1, "Acme", [make_job("1")])
    run2 = storage.start_run()
    storage.save_company_jobs(run2, "Acme", [make_job("1", title="Titre modifié")])

    jobs = storage.get_jobs()
    assert len(jobs) == 1
    assert jobs[0].title == "Titre modifié"


def test_companies_are_independent(storage: Storage) -> None:
    """Une entreprise non collectée lors d'un run n'est pas touchée (fetch en échec)."""
    run1 = storage.start_run()
    storage.save_company_jobs(run1, "Acme", [make_job("1", company="Acme")])
    storage.save_company_jobs(run1, "Beta", [make_job("1", company="Beta")])

    run2 = storage.start_run()
    storage.save_company_jobs(run2, "Acme", [])  # Beta n'est pas re-collectée

    statuses = {(j.company, j.external_id): j.status for j in storage.get_jobs()}
    assert statuses == {("Acme", "1"): "closed", ("Beta", "1"): "new"}


def test_persistence_across_connections(tmp_path: Path) -> None:
    """Les données survivent à la fermeture/réouverture de la base."""
    db = tmp_path / "test.db"
    with Storage(db) as s:
        run_id = s.start_run()
        s.save_company_jobs(run_id, "Acme", [make_job("1")])

    with Storage(db) as s:
        assert len(s.get_jobs()) == 1
