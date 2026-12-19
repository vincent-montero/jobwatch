"""Connecteurs ATS.

Chaque module de connecteur expose la même interface :
    fetch_jobs(company: Company, client: HttpClient) -> list[Job]

FETCHERS associe le nom d'ATS déclaré dans companies.yaml à sa fonction de fetch.
"""

from jobwatch.connectors import ashby, greenhouse, lever

FETCHERS = {
    "greenhouse": greenhouse.fetch_jobs,
    "ashby": ashby.fetch_jobs,
    "lever": lever.fetch_jobs,
}
