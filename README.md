# jobwatch

Veille centralisée des offres d'emploi pharma / biotech / tech santé.
Projet personnel à visée pédagogique : centraliser les offres publiées sur les
pages Careers d'une liste d'entreprises (via les API publiques de leurs ATS),
les normaliser, les dédupliquer, les filtrer et produire une vue centralisée
(CSV + rapport HTML statique local).

## Stack

- Python ≥ 3.12, projet géré avec [uv](https://docs.astral.sh/uv/)
- ruff (lint + format), pytest (tests)
- httpx (client HTTP), pydantic (modèles validés), PyYAML (configuration)
- À venir : sqlite3 (stdlib, état et déduplication), Jinja2 (rapport HTML)

## Installation

```bash
uv sync            # crée .venv, installe Python 3.12 si besoin + les dépendances
```

## Utilisation

```bash
uv run jobwatch list-companies   # entreprises configurées
uv run jobwatch fetch            # collecte les offres de toutes les entreprises actives
uv run jobwatch fetch --company owkin   # une seule entreprise (nom ou token)
```

## Tests et qualité

```bash
uv run pytest -v   # lancer les tests (aucun appel réseau : fixtures + mocks)
uv run ruff check  # vérifier le code (lint)
uv run ruff format # formater le code
```

## Structure

```
companies.yaml           # entreprises suivies (nom, catégorie, ats, token, actif)
src/jobwatch/
├── __init__.py
├── cli.py               # commandes list-companies / fetch (argparse)
├── config.py            # chargement et validation de companies.yaml (pydantic)
├── models.py            # modèle Job normalisé (pydantic)
├── http_client.py       # client HTTP partagé : User-Agent, timeouts, retries, rate limiting
└── connectors/
    ├── __init__.py      # registre FETCHERS : ats -> fonction de fetch
    ├── greenhouse.py    # API boards-api.greenhouse.io (US + UE)
    └── ashby.py         # API api.ashbyhq.com/posting-api
tests/
├── fixtures/            # réponses JSON réelles des API (extraits)
├── helpers.py           # chargement de fixtures + StubClient (tests sans réseau)
├── test_*.py
```

Layout `src/` : le package est installé en mode éditable dans `.venv` par `uv sync`,
donc `import jobwatch` fonctionne partout sans manipulation de `PYTHONPATH`.

## Entreprises suivies (tokens vérifiés réellement le 2026-12-19)

| Entreprise | ATS | Token | Offres (constatées) |
|---|---|---|---|
| Anthropic | Greenhouse | `anthropic` | 726 |
| Isomorphic Labs | Greenhouse | `isomorphiclabs` | 39 |
| Ultragenyx | Greenhouse | `ultragenyxpharmaceutical` | 7 |
| Kyowa Kirin (entité US) | Greenhouse | `kyowakirinusa90` | 19 |
| Bioptimus | Greenhouse | `bioptimus8` | 2 |
| Owkin | Ashby | `owkin` | 8 |

Notes de vérification :
- L'hôte `boards-api.eu.greenhouse.io` **n'existe pas** : l'API Greenhouse unique
  (`boards-api.greenhouse.io`) sert les boards US et UE.
- DeepMind utilise Google Careers (propriétaire) dont le robots.txt **interdit**
  le scraping de la page de résultats : écarté du projet.
- Kyowa Kirin Europe : site careers introuvable (redirection vers un domaine mort) ;
  l'entité US est suivie en attendant.

## Règles réseau (appliquées dans http_client.py)

- User-Agent identifiable, timeout de 30 s ;
- retries avec backoff exponentiel sur erreurs transitoires (429, 5xx, réseau),
  en suivant l'en-tête `Retry-After` si présent ; pas de retry sur les 4xx définitives ;
- maximum 1 requête/seconde par hôte ;
- respect des robots.txt et des CGU ; aucun contournement d'authentification.

## Avancement par phases

- **Phase 0** ✅ — Mise en place : uv, structure `src/`, ruff, pytest.
- **Phase 1** ✅ — Connecteurs Greenhouse + Ashby, `companies.yaml`, modèle `Job`,
  client HTTP partagé, CLI `list-companies` / `fetch`. 801 offres collectées en conditions réelles.
- **Phase 2** (prochaine) — Stockage SQLite, déduplication, diff entre exécutions, export CSV.
- Phases suivantes : Lever, SmartRecruiters/Workable, filtres + rapport HTML, Workday,
  sources moins structurées, automatisation GitHub Actions.

## Concepts appris

- **Phase 0** : uv (environnement virtuel, `uv.lock`), `pyproject.toml`, layout `src/`
  + installation éditable, pytest (`test_*`, `assert`), ruff (règles E, F, I, UP).
- **Phase 1** : YAML et `safe_load`, pydantic (validation, parsing, `ValidationError`,
  valeurs par défaut), HTTP/REST (codes de statut), retries avec backoff exponentiel,
  rate limiting par hôte, injection de dépendances pour tester sans réseau
  (`StubClient`, `httpx.MockTransport`), argparse (sous-commandes), normalisation
  heuristique de données réelles imparfaites.
