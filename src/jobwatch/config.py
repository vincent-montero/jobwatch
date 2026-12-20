"""Chargement et validation de companies.yaml."""

from pathlib import Path

import yaml
from pydantic import BaseModel

# Chemin par défaut : companies.yaml à la racine du projet
# (config.py est dans src/jobwatch/, donc 3 niveaux au-dessus).
DEFAULT_COMPANIES_FILE = Path(__file__).parent.parent.parent / "companies.yaml"


class Company(BaseModel):
    """Une entreprise suivie, telle que déclarée dans companies.yaml."""

    name: str
    category: str  # pharma, biotech, tech, medtech...
    ats: str  # greenhouse, ashby, lever, smartrecruiters, successfactors,
    #         workable, workday, phenom, avature, teamtailor, jobvite, unknown
    token: str  # identifiant propre à l'ATS (peut être vide si unknown)
    active: bool = True


def load_companies(path: str | Path = DEFAULT_COMPANIES_FILE) -> list[Company]:
    """Lit le fichier YAML et valide chaque entrée avec le modèle Company.

    Lève pydantic.ValidationError si une entrée est invalide (champ manquant,
    mauvais type...), et yaml.YAMLError si le fichier est mal formé.
    """
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return [Company(**entry) for entry in data["companies"]]
