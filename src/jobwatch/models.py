"""Modèles de données normalisés de jobwatch.

Job est le format commun de sortie de tous les connecteurs : chaque ATS
a sa propre structure de réponse, les connecteurs la traduisent en Job.
"""

from datetime import datetime

from pydantic import BaseModel


class Job(BaseModel):
    """Une offre d'emploi normalisée, indépendante de l'ATS source."""

    company: str
    ats: str
    external_id: str  # identifiant chez l'ATS, unique par (company, external_id)
    title: str
    locations: list[str]  # une offre peut avoir plusieurs lieux
    url: str
    department: str | None = None
    remote: bool | None = None  # None = information non fournie par l'ATS
    posted_at: datetime | None = None
