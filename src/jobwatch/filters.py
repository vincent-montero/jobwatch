"""Filtres appliqués À LA LECTURE (au moment du rapport), configurés dans filters.yaml.

Tout est stocké en base : les filtres ne font que sélectionner la vue.
Si les critères évoluent, on modifie filters.yaml, pas besoin de re-collecter.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from jobwatch.models import Job

DEFAULT_FILTERS_FILE = Path(__file__).parent.parent.parent / "filters.yaml"


def _compile(patterns: list[str]) -> list[re.Pattern]:
    """Compile chaque motif comme mot/expression entière, insensible à la casse.

    Les lookarounds (?<!\\w) et (?!\\w) vérifient qu'aucun caractère
    alphanumérique ne précède/suit le motif. Préférés à \\b, qui échoue après un
    caractère non alphanumérique (ex. le point final de « u.s. »).
    """
    return [
        re.compile(r"(?<!\w)" + re.escape(p) + r"(?!\w)", re.IGNORECASE) for p in patterns
    ]


@dataclass
class Filters:
    """Règles de filtrage ; les motifs sont compilés en regex à la construction."""

    include: list[str]
    exclude: list[str]
    europe: list[str]
    us: list[str]

    def __post_init__(self) -> None:
        self.include_re = _compile(self.include)
        self.exclude_re = _compile(self.exclude)
        self.europe_re = _compile(self.europe)
        self.us_re = _compile(self.us)


def load_filters(path: str | Path = DEFAULT_FILTERS_FILE) -> Filters:
    """Lit filters.yaml et compile les motifs."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return Filters(
        include=data["keywords"]["include"],
        exclude=data["keywords"]["exclude"],
        europe=data["location"]["europe_patterns"],
        us=data["location"]["us_patterns"],
    )


def keyword_match(job: Job, filters: Filters) -> bool:
    """Au moins un motif include dans le titre ou le department, et aucun exclude."""
    text = f"{job.title} {job.department or ''}"
    if any(p.search(text) for p in filters.exclude_re):
        return False
    return any(p.search(text) for p in filters.include_re)


def location_match(job: Job, filters: Filters) -> bool:
    """Règle de localisation, dans l'ordre (voir filters.yaml) :
    1. un motif Europe matche les lieux -> retenu ;
    2. sinon un motif US matche -> exclu (même si remote) ;
    3. sinon remote == True -> retenu ;
    4. sinon -> exclu.
    """
    text = " | ".join(job.locations)
    if any(p.search(text) for p in filters.europe_re):
        return True
    if any(p.search(text) for p in filters.us_re):
        return False
    return job.remote is True


def select_jobs(jobs: list[Job], filters: Filters) -> list[Job]:
    """Retient les offres passant À LA FOIS les filtres mots-clés et localisation."""
    return [
        job for job in jobs if keyword_match(job, filters) and location_match(job, filters)
    ]
