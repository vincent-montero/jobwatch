# jobwatch

Veille centralisée des offres d'emploi pharma / biotech / tech santé.
Projet personnel à visée pédagogique : centraliser les offres publiées sur les
pages Careers d'une liste d'entreprises (via les API publiques de leurs ATS),
les normaliser, les dédupliquer, les filtrer et produire une vue centralisée
(CSV + rapport HTML statique local + interface web interactive).

## Stack

- Python ≥ 3.12, projet géré avec [uv](https://docs.astral.sh/uv/)
- ruff (lint + format), pytest (tests)
- httpx (client HTTP), pydantic (modèles validés), PyYAML (configuration)
- sqlite3 (stdlib, état et déduplication), Jinja2 (rapport HTML)
- FastAPI + uvicorn (interface web locale, ajoutée le 2026-12-20)

## Installation

```bash
uv sync            # crée .venv, installe Python 3.12 si besoin + les dépendances
```

## Utilisation

```bash
uv run jobwatch list-companies   # entreprises configurées
uv run jobwatch fetch            # collecte + enregistrement en base + diff affiché
uv run jobwatch fetch --company owkin   # une seule entreprise (nom ou token)
uv run jobwatch fetch --company X --min-interval 15.0  # pacing lent (WAF)
uv run jobwatch export-csv       # exporte la base vers jobs.csv
uv run jobwatch export-csv --status new --output nouvelles.csv  # filtré par status
uv run jobwatch report           # génère report.html (filtré selon filters.yaml)
uv run jobwatch report --all     # sans filtre, toutes les offres de la base
uv run jobwatch serve            # interface web sur http://localhost:8000
uv run jobwatch serve --port 3000 --reload  # port custom + auto-reload
```

## Tests et qualité

```bash
uv run pytest -v   # lancer les tests (aucun appel réseau : fixtures + mocks)
uv run ruff check  # vérifier le code (lint)
uv run ruff format # formater le code
```

## Structure

```
companies.yaml           # 28 entreprises suivies (nom, catégorie, ats, token, actif)
filters.yaml             # filtres appliqués À LA LECTURE (mots-clés, localisation)
src/jobwatch/
├── __init__.py
├── cli.py               # commandes list-companies / fetch / export-csv / report / serve
├── config.py            # chargement et validation de companies.yaml (pydantic)
├── models.py            # modèle Job normalisé (pydantic)
├── http_client.py       # client HTTP partagé : User-Agent, timeouts, retries, rate limiting
├── storage.py           # SQLite : runs, jobs, cycle de vie new/open/closed, diff
├── filters.py           # filtres mots-clés + localisation (filters.yaml)
├── report.py            # export CSV + rapport HTML (Jinja2)
├── server.py            # FastAPI : API JSON + sert la page HTML
└── connectors/
    ├── __init__.py      # registre FETCHERS : ats -> fonction de fetch
    ├── greenhouse.py    # API boards-api.greenhouse.io (US + UE)
    ├── ashby.py         # API api.ashbyhq.com/posting-api
    ├── lever.py         # API api.lever.co/v0/postings (liste JSON nue)
    ├── smartrecruiters.py # API api.smartrecruiters.com/v1 (pagination offset)
    ├── successfactors.py # GET /search/?startRow=N, parsing HTML (2 layouts)
    ├── workable.py      # POST apply.workable.com/api/v3 (pagination par curseur)
    └── workday.py       # POST {host}/wday/cxs/{tenant}/{site}/jobs (20/page)
templates/
├── report.html.j2       # template Jinja2 du rapport HTML statique
└── index.html           # SPA vanilla JS : interface web interactive
tests/
├── fixtures/            # réponses JSON/HTML réelles des API (extraits)
│   └── successfactors/  # pages HTML réelles (10 tenants)
├── helpers.py           # chargement de fixtures + StubClient (tests sans réseau)
├── test_server.py       # tests API FastAPI
├── test_successfactors.py # tests connecteur SuccessFactors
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
| Mistral AI | Ashby | `mistral.ai` | 294 |
| Aqemia | Lever | `aqemia.com` | 0 (board vide au 2026-12-19) |
| Sobi | SmartRecruiters | `Sobi` | 83 |
| Hugging Face | Workable | `huggingface` | 5 |
| Ascendis Pharma | Workable | `ascendis-pharma` | 70 |
| Sanofi | Workday | `https://sanofi.wd3.myworkdayjobs.com/SanofiCareers` | 1160 |
| Biogen | Workday | `https://biibhr.wd3.myworkdayjobs.com/external` | 233 |
| argenx | Workday | `https://argenx.wd3.myworkdayjobs.com/External_Careers` | 179 |
| AstraZeneca | Workday | `https://astrazeneca.wd3.myworkdayjobs.com/Careers` | 1373 |
| Takeda | Workday | `https://takeda.wd3.myworkdayjobs.com/External` | ? (maintenance au 2026-12-19) |
| Ipsen | Workday | `https://ipsen.wd103.myworkdayjobs.com/Ipsen_Careers` | ? (429 WAF à la vérif) |
| Pfizer | Workday | `https://pfizer.wd1.myworkdayjobs.com/PfizerCareers` | ? (429 WAF à la vérif) |

Notes de vérification :
- L'hôte `boards-api.eu.greenhouse.io` **n'existe pas** : l'API Greenhouse unique
  (`boards-api.greenhouse.io`) sert les boards US et UE.
- DeepMind utilise Google Careers (propriétaire) dont le robots.txt **interdit**
  le scraping de la page de résultats : écarté du projet.
- Kyowa Kirin Europe : site careers introuvable (redirection vers un domaine mort) ;
  l'entité US est suivie en attendant.
- Phase 3 : Mistral utilise Ashby (pas Lever) ; le board Lever d'Aqemia (slug
  `aqemia.com`, instance US) existe mais était vide à la vérification ; InstaDeep
  (site WordPress à board JavaScript, pas d'API publique) est reporté en phase 7.
- Phase 4 : Biogen utilise Workday (`biibhr.wd3.myworkdayjobs.com/external`,
  reporté en phase 6). SmartRecruiters : le robots.txt de l'hôte API interdit tout
  mais la documentation officielle désigne l'endpoint Posting API comme public par
  design — choix validé par l'utilisateur, documenté dans le connecteur. Workable :
  endpoint POST non documenté extrait du bundle JS du frontend, pagination par
  curseur `nextPage` (clé `token` dans le corps).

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
- **Phase 2** ✅ — Stockage SQLite (`jobwatch.db`, tables `runs` et `jobs`, clé primaire
  `(company, external_id)`), cycle de vie `new`/`open`/`closed`, diff entre exécutions,
  export CSV. Une entreprise dont le fetch échoue n'est pas touchée (on ne déclare
  disparues que des offres qu'on a pu vérifier absentes).
- **Phase 3** ✅ — Connecteur Lever (réponse = liste JSON nue, `createdAt` en
  millisecondes, `workplaceType` remote/onsite/hybrid). Mistral ajouté via le
  connecteur Ashby existant (294 offres). Aqemia configurée sur Lever (board vide :
  cas réel géré). Fixtures Lever structurelles issues de boards réels non suivis
  (palantir, runlaminar), étiquetées dans `tests/fixtures/README.md`.
- **Phase 4** ✅ — Connecteurs SmartRecruiters (Sobi, 83 offres, pagination
  offset/limit) et Workable (Hugging Face 5 offres, Ascendis 70 offres,
  endpoint POST rétro-ingénieré, pagination par curseur). `HttpClient.post()`
  ajouté (mêmes règles réseau). Biogen reporté en phase 6 (Workday).
- **Phase 5** ✅ — Filtres appliqués À LA LECTURE (`filters.yaml` + `filters.py` :
  mots-clés include/exclude en mot entier, règle de localisation ordonnée
  Europe > exclusion US > remote > exclusion) et rapport HTML statique Jinja2
  (`templates/report.html.j2`, nouvelles offres d'abord, regroupées par entreprise,
  auto-échappement HTML). Commande `report [--all]`. Essai à blanc sur la base
  réelle : 18 offres sélectionnées sur 1253 ; mot-clé « ai » retiré car trop large
  (rôles commerciaux). Limite documentée : un remote sans indice US ni Europe
  (ex. Canada) est retenu par la règle 3.
- **Phase 6** ✅ — Connecteur Workday (endpoint POST non documenté, 20 offres/page,
  token = URL de base du site parsée en host/tenant/site). 7 entreprises ajoutées
  (Sanofi, Biogen, argenx, AstraZeneca vérifiés ; Takeda en maintenance, Ipsen et
  Pfizer en 429 WAF à la vérification — à retester). Fetch réel argenx : 179/179
  offres. Bug réel attrapé et corrigé : le champ `total` vaut 0 sur les pages
  suivantes → terminaison sur « page partielle » (< 20 résultats). Limite WAF
  documentée : Cloudflare throttle après ~2-3 requêtes rapprochées (cooldown de
  plusieurs minutes) ; la CLI isole les erreurs par entreprise et préserve les
  données. À calibrer : les lieux Workday (« Verna », « Germany - Field ») dans
  filters.yaml après un fetch Sanofi.
- **Phase 7** (prochaine) — Sources moins structurées : InstaDeep (WordPress),
  flux RSS Avature (Astellas), SAP SuccessFactors (Servier, Chiesi, Recordati,
  Daiichi Sankyo, LEO Pharma, Alnylam, Grünenthal), tableaux HTML (Novartis,
  Lundbeck). Commencer par RSS/sitemap avant parsing HTML.

## Concepts appris

- **Phase 0** : uv (environnement virtuel, `uv.lock`), `pyproject.toml`, layout `src/`
  + installation éditable, pytest (`test_*`, `assert`), ruff (règles E, F, I, UP).
- **Phase 1** : YAML et `safe_load`, pydantic (validation, parsing, `ValidationError`,
  valeurs par défaut), HTTP/REST (codes de statut), retries avec backoff exponentiel,
  rate limiting par hôte, injection de dépendances pour tester sans réseau
  (`StubClient`, `httpx.MockTransport`), argparse (sous-commandes), normalisation
  heuristique de données réelles imparfaites.
- **Phase 2** : SQLite et le module `sqlite3` (base sans serveur dans un fichier),
  SQL (CREATE/INSERT/UPDATE/SELECT, paramètres liés `?`, clé primaire composite),
  types SQLite (booléen en INTEGER, dates en texte ISO, listes en JSON),
  cycle de vie new/open/closed et diff entre runs, module `csv` (DictWriter),
  fixtures pytest (`tmp_path`), test d'intégration de toute la chaîne sur fixtures.
- **Phase 3** : formats de réponse hétérogènes selon les ATS (dict vs liste nue),
  timestamps Unix en millisecondes vs chaînes ISO, enum métier (workplaceType) et
  choix de normalisation (hybrid -> None), fixtures structurelles étiquetées,
  bug attrapé en conditions réelles (filtre `--company` en égalité exacte au lieu
  de sous-chaîne, silence trompeur) corrigé avec test de non-régression.
- **Phase 4** : pagination à offset (SmartRecruiters) vs pagination par curseur
  (Workable, curseur `nextPage` renvoyé sous la clé `token`), rétro-ingénierie
  d'un endpoint non documenté depuis un bundle JS minifié, validation stricte des
  clés de corps POST (« Not allowed »), stub à réponses séquencées pour tester
  la pagination, arbitrage robots.txt vs documentation officielle documenté.
- **Phase 5** : filtrage à la lecture vs à la collecte (choix : lecture, pour
  pouvoir faire évoluer les critères sans re-collecter), motifs « mot entier »
  par lookarounds regex `(?<!\w)...(?!\w)` (préférés à `\b`), compilation des
  motifs une fois (`__post_init__`), règle de localisation ordonnée, Jinja2
  (templates, macros, filtres, auto-échappement contre l'injection HTML),
  essai à blanc sur données réelles pour calibrer les motifs.
- **Phase 6** : parsing d'URL (urlparse) pour dériver host/tenant/site d'un token,
  terminaison de pagination robuste (« page partielle » plutôt que champ total,
  qui vaut 0 sur les pages suivantes — bug attrapé en réel), dates ISO sans
  timezone (mise en UTC explicite), gestion de la variabilité des formats
  (identifiants de réquisition, locationsText), comportement face à un WAF
  (429, cooldowns, pages de maintenance) : échec isolé et données préservées.
