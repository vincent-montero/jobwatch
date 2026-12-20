"""Tests de l'API web (server.py) avec TestClient FastAPI.

TestClient simule des requêtes HTTP sans lancer de vrai serveur :
on teste la logique de filtrage de /api/jobs sur une base SQLite temporaire.
"""

import pytest
from fastapi.testclient import TestClient

from jobwatch.models import Job
from jobwatch.server import app
from jobwatch.storage import Storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Client de test avec une base SQLite temporaire remplie de fixtures.

    On simule deux runs pour obtenir un mix de statuses réaliste :
    - run 1 : 3 offres insérées (toutes 'new')
    - run 2 : les mêmes 3 + 1 nouvelle -> les 3 passent 'open', la nouvelle est 'new'
    """
    db_path = tmp_path / "test.db"

    # On redirige DEFAULT_DB_PATH vers notre base temporaire.
    monkeypatch.setattr("jobwatch.server.DEFAULT_DB_PATH", db_path)

    def make_job(company, ext_id, title, locations, url, status, remote=None, dept=None):
        return Job(
            company=company,
            ats="workday",
            external_id=ext_id,
            title=title,
            locations=locations,
            url=url,
            department=dept,
            remote=remote,
            status=status,
            first_seen="2026-01-01T00:00:00+00:00",
            last_seen="2026-01-01T00:00:00+00:00",
        )

    sanofi_lead = make_job(
        "Sanofi", "1", "Clinical Program Lead", ["Paris, France"],
        "https://example.com/1", "new", remote=True, dept="Clinical Development",
    )
    sanofi_sales = make_job(
        "Sanofi", "2", "Account Executive", ["New York, US"],
        "https://example.com/2", "new", remote=False,
    )
    owkin_ml = make_job(
        "Owkin", "3", "Machine Learning Scientist", ["Paris, France"],
        "https://example.com/3", "new", dept="AI",
    )
    sanofi_new = make_job(
        "Sanofi", "4", "Regulatory Affairs Lead", ["Lyon, France"],
        "https://example.com/4", "new", remote=True,
    )

    with Storage(db_path) as storage:
        # Run 1 : les 3 premières offres
        run1 = storage.start_run()
        storage.save_company_jobs(run1, "Sanofi", [sanofi_lead, sanofi_sales])
        storage.save_company_jobs(run1, "Owkin", [owkin_ml])
        storage.finish_run(run1)

        # Run 2 : les mêmes + 1 nouvelle chez Sanofi
        # -> les 3 anciennes passent 'open', la nouvelle est 'new'
        run2 = storage.start_run()
        storage.save_company_jobs(run2, "Sanofi", [sanofi_lead, sanofi_sales, sanofi_new])
        storage.save_company_jobs(run2, "Owkin", [owkin_ml])
        storage.finish_run(run2)

    return TestClient(app)


def test_index_returns_html(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "jobwatch" in resp.text


def test_api_jobs_returns_all_in_all_view(client):
    resp = client.get("/api/jobs", params={"view": "all"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_in_db"] == 4
    assert data["displayed"] == 4
    assert len(data["jobs"]) == 4


def test_api_jobs_filter_by_status(client):
    # 1 seule offre 'new' (Regulatory Affairs Lead, apparue au run 2)
    resp = client.get("/api/jobs", params={"view": "all", "status": "new"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["title"] == "Regulatory Affairs Lead"

    # 3 offres 'open'
    resp = client.get("/api/jobs", params={"view": "all", "status": "open"})
    data = resp.json()
    assert data["displayed"] == 3


def test_api_jobs_filter_by_company(client):
    resp = client.get("/api/jobs", params={"view": "all", "company": "sanofi"})
    data = resp.json()
    assert data["displayed"] == 3
    assert all(j["company"] == "Sanofi" for j in data["jobs"])


def test_api_jobs_filter_by_search_query(client):
    resp = client.get("/api/jobs", params={"view": "all", "q": "machine learning"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["company"] == "Owkin"


def test_api_jobs_combined_filters(client):
    # Sanofi + open -> les 2 anciennes offres Sanofi (pas la nouvelle)
    resp = client.get(
        "/api/jobs",
        params={"view": "all", "company": "sanofi", "status": "open"},
    )
    data = resp.json()
    assert data["displayed"] == 2
    titles = {j["title"] for j in data["jobs"]}
    assert titles == {"Clinical Program Lead", "Account Executive"}


def test_api_companies(client):
    resp = client.get("/api/companies")
    assert resp.status_code == 200
    assert resp.json() == ["Owkin", "Sanofi"]


def test_api_jobs_filter_by_remote_true(client):
    # Sanofi lead (remote=True) + Sanofi new (remote=True) = 2 offres remote
    resp = client.get("/api/jobs", params={"view": "all", "remote": "true"})
    data = resp.json()
    assert data["displayed"] == 2
    assert all(j["remote"] is True for j in data["jobs"])


def test_api_jobs_filter_by_remote_false(client):
    # Sanofi sales (remote=False) = 1 seule offre sur site
    resp = client.get("/api/jobs", params={"view": "all", "remote": "false"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["title"] == "Account Executive"


def test_api_jobs_filter_by_remote_null(client):
    # Owkin ML (remote=None) = 1 seule offre hybride/inconnue
    resp = client.get("/api/jobs", params={"view": "all", "remote": "null"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["company"] == "Owkin"


def test_api_jobs_filter_by_category(client):
    # Sanofi = pharma (3 offres), Owkin = tech (1 offre)
    resp = client.get("/api/jobs", params={"view": "all", "category": "pharma"})
    data = resp.json()
    assert data["displayed"] == 3
    assert all(j["category"] == "pharma" for j in data["jobs"])

    resp = client.get("/api/jobs", params={"view": "all", "category": "tech"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["company"] == "Owkin"
    assert data["jobs"][0]["category"] == "tech"


def test_api_jobs_filter_by_location(client):
    # "Paris" matche Sanofi lead + Owkin ML (tous deux à Paris)
    resp = client.get("/api/jobs", params={"view": "all", "location": "paris"})
    data = resp.json()
    assert data["displayed"] == 2
    companies = {j["company"] for j in data["jobs"]}
    assert companies == {"Sanofi", "Owkin"}

    # "Lyon" ne matche que la nouvelle offre Sanofi
    resp = client.get("/api/jobs", params={"view": "all", "location": "lyon"})
    data = resp.json()
    assert data["displayed"] == 1
    assert data["jobs"][0]["title"] == "Regulatory Affairs Lead"


def test_api_jobs_combined_category_and_remote(client):
    # pharma + remote=true -> Sanofi lead + Sanofi new (2 offres)
    resp = client.get(
        "/api/jobs",
        params={"view": "all", "category": "pharma", "remote": "true"},
    )
    data = resp.json()
    assert data["displayed"] == 2


def test_api_categories(client):
    resp = client.get("/api/categories")
    assert resp.status_code == 200
    # Sanofi=pharma, Owkin=tech -> les catégories présentes dans companies.yaml
    categories = resp.json()
    assert "pharma" in categories
    assert "tech" in categories


def test_api_locations(client):
    resp = client.get("/api/locations")
    assert resp.status_code == 200
    locations = resp.json()
    assert "Paris, France" in locations
    assert "Lyon, France" in locations
    assert "New York, US" in locations
