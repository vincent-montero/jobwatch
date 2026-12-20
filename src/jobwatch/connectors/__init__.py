"""Connecteurs ATS.

Chaque module de connecteur expose la même interface :
    fetch_jobs(company: Company, client: HttpClient) -> list[Job]

FETCHERS associe le nom d'ATS déclaré dans companies.yaml à sa fonction de fetch.
"""

from jobwatch.connectors import (
    ashby,
    greenhouse,
    lever,
    smartrecruiters,
    successfactors,
    workable,
    workday,
)

FETCHERS = {
    "greenhouse": greenhouse.fetch_jobs,
    "ashby": ashby.fetch_jobs,
    "lever": lever.fetch_jobs,
    "smartrecruiters": smartrecruiters.fetch_jobs,
    "successfactors": successfactors.fetch_jobs,
    "workable": workable.fetch_jobs,
    "workday": workday.fetch_jobs,
}
