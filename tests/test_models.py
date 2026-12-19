"""Tests du modèle Job."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from jobwatch.models import Job


def test_job_minimal() -> None:
    job = Job(
        company="Owkin",
        ats="ashby",
        external_id="abc-123",
        title="Research Scientist",
        locations=["Paris"],
        url="https://jobs.ashbyhq.com/owkin/abc-123",
    )
    # Les champs optionnels ont des valeurs par défaut.
    assert job.department is None
    assert job.remote is None
    assert job.posted_at is None


def test_job_missing_required_field() -> None:
    with pytest.raises(ValidationError):
        Job(company="Owkin", ats="ashby", external_id="abc-123")  # title, locations, url manquent


def test_job_parses_iso_datetime() -> None:
    # pydantic convertit automatiquement une chaîne ISO 8601 en datetime.
    job = Job(
        company="Owkin",
        ats="ashby",
        external_id="abc-123",
        title="Research Scientist",
        locations=["Paris"],
        url="https://jobs.ashbyhq.com/owkin/abc-123",
        posted_at="2026-12-01T10:00:00Z",
    )
    assert job.posted_at == datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def test_job_rejects_wrong_type() -> None:
    with pytest.raises(ValidationError):
        Job(
            company="Owkin",
            ats="ashby",
            external_id="abc-123",
            title="Research Scientist",
            locations="Paris",  # str au lieu de list[str]
            url="https://jobs.ashbyhq.com/owkin/abc-123",
        )
