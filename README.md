# jobwatch

Veille centralisée des offres d'emploi pharma / biotech / tech santé.
Projet personnel à visée pédagogique : centraliser les offres publiées sur les
pages Careers d'une liste d'entreprises (via les API publiques de leurs ATS),
les normaliser, les dédupliquer, les filtrer et produire une vue centralisée
(CSV + rapport HTML statique local).

## Stack

- Python ≥ 3.12, projet géré avec [uv](https://docs.astral.sh/uv/)
- ruff (lint + format), pytest (tests)
- À venir selon les phases : httpx, pydantic, sqlite3 (stdlib), PyYAML, Jinja2

## Installation

```bash
uv sync            # crée .venv, installe Python 3.12 si besoin + les dépendances
```

## Commandes utiles

```bash
uv run pytest -v   # lancer les tests
uv run ruff check  # vérifier le code (lint)
uv run ruff format # formater le code
```

## Structure

```
src/jobwatch/
├── __init__.py
├── cli.py             # point d'entrée ligne de commande (fetch, report, list-companies)
└── connectors/        # un module par ATS (Greenhouse, Lever, Workday...)
tests/                 # tests pytest (+ fixtures JSON des réponses d'API)
companies.yaml         # liste des entreprises suivies (phase 1+)
```

Layout `src/` : le package est installé en mode éditable dans `.venv` par `uv sync`,
donc `import jobwatch` fonctionne partout sans manipulation de `PYTHONPATH`.

## Avancement par phases

- **Phase 0** ✅ — Mise en place : uv, structure `src/`, ruff, pytest, premier test.
- **Phase 1** (à venir) — Connecteur Greenhouse + `companies.yaml`.
- Phases suivantes : modèle Job + SQLite + diff + CSV, Lever, SmartRecruiters/Workable,
  filtres + rapport HTML, Workday, sources moins structurées, automatisation GitHub Actions.

## Concepts appris (phase 0)

- **uv** : gestion du projet, de l'environnement virtuel (`.venv`) et de Python lui-même.
- **pyproject.toml** : fichier de configuration central (métadonnées, dépendances, outils).
- **uv.lock** : versions exactes des dépendances, pour des installations reproductibles.
- **Layout `src/` + installation éditable** : le package pointe vers les sources.
- **pytest** : fonctions `test_*` découvertes automatiquement, vérifications par `assert`.
- **ruff** : lint (règles E, F, I, UP) et formatage, configurés dans `pyproject.toml`.
