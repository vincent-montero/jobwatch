"""Modèles de données normalisés de jobwatch.

Job est le format commun de sortie de tous les connecteurs : chaque ATS
a sa propre structure de réponse, les connecteurs la traduisent en Job.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# Les trois états possibles d'une offre dans notre suivi.
JobStatus = Literal["new", "open", "closed"]


class Job(BaseModel):
    """Une offre d'emploi normalisée, indépendante de l'ATS source.

    first_seen, last_seen et status décrivent NOTRE historique de collecte :
    ils sont remplis par le stockage (storage.py), pas par les connecteurs.
    """

    company: str
    ats: str
    external_id: str  # identifiant chez l'ATS, unique par (company, external_id)
    title: str
    locations: list[str]  # une offre peut avoir plusieurs lieux
    url: str
    department: str | None = None
    remote: bool | None = None  # None = information non fournie par l'ATS
    posted_at: datetime | None = None
    first_seen: datetime | None = None  # première collecte où on l'a vue
    last_seen: datetime | None = None  # dernière collecte où on l'a vue
    status: JobStatus | None = None  # new / open / closed
