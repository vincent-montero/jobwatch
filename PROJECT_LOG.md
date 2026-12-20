# jobwatch — Journal de projet & passation de session

> Document de reprise : lire ce fichier en premier dans une nouvelle session.
> Dernière mise à jour : 2026-12-20 soir (recensement final : 109 entreprises, ~15900 offres, JnJ/Abbott ajoutés).

## 1. Le projet en une page

**Objectif** : veille centralisée des offres d'emploi pharma / biotech / tech santé.
Récupérer les offres via les API publiques des ATS des entreprises suivies,
les normaliser, les dédupliquer, repérer nouvelles/disparues, filtrer selon des
critères personnels, et produire une vue centralisée (CSV + rapport HTML local).
Plus tard : exécution hebdomadaire automatique + notification.

**Utilisateur** : pharmacien, docteur en chimie médicinale, data scientist en
développement du médicament. Python confirmé, pas de formation info initiale.
Projet **personnel à visée pédagogique** : il veut comprendre les technologies,
pas seulement un outil qui marche.

**Critères de recherche** (dans `filters.yaml`) :
- postes de pilotage de programmes : program/asset/project lead, clinical
  development, regulatory strategy, pharmacometrics / quantitative pharmacology,
  data science / IA appliquée au développement du médicament ;
- pas de CRO ;
- basé à Marseille : télétravail, ou 1-2 jours de présentiel max (ex. Paris) ;
  France, Europe, « remote EMEA » ; exclure les postes réservés aux US.

**Règles de collaboration avec l'assistant** (à respecter dans toute session) :
- expliquer avant chaque étape (concept, choix techniques, alternatives écartées) ;
- petits incréments testables, **arrêt après chaque incrément pour validation** ;
- l'utilisateur a choisi de **sauter les exercices de code** pour l'instant :
  l'assistant code, explique les concepts, l'utilisateur peut redemander la main
  sur une partie précise à tout moment ;
- ne jamais introduire de bibliothèque/pattern sans l'expliquer ; simplicité
  avant abstraction prématurée ; jamais de code que l'utilisateur ne pourrait
  pas expliquer après revue ;
- **règles réseau obligatoires** : User-Agent identifiable, timeouts, retries
  avec backoff exponentiel, max 1 req/s par hôte, respect CGU et robots.txt,
  aucun contournement d'auth/captcha ;
- **avant de coder un connecteur** : interroger réellement l'endpoint, montrer
  la structure de la réponse, sauvegarder une fixture de test. Les documentations
  et indications peuvent être fausses/périmées : tout vérifier.

## 2. Stack et commandes

- Python ≥ 3.12 (uv gère le Python 3.12 lui-même), projet géré par **uv**
  (`pyproject.toml`, `uv.lock`, `.venv`, layout `src/` + install éditable).
- **ruff** (lint E,F,I,UP + format, line-length 100), **pytest**.
- Dépendances runtime : **httpx**, **pydantic**, **PyYAML**, **Jinja2**,
  **fastapi** + **uvicorn** (serveur web local, ajoutés le 2026-12-20),
  **curl-cffi** (client HTTP libcurl pour contourner le fingerprinting TLS
  du WAF Workday, ajouté le 2026-12-20).
  **sqlite3** (stdlib) pour le stockage.
- Pas de navigateur headless. Dépôt Git **local uniquement** pour l'instant
  (dépôt GitHub PRIVÉ à créer avant la phase 8).

```bash
cd ~/code-projects/jobwatch
uv sync                          # installer / mettre à jour l'environnement
uv run pytest -q                 # tests (aucun réseau : fixtures + mocks)
uv run ruff check                # lint
uv run jobwatch list-companies   # entreprises configurées
uv run jobwatch fetch            # collecte toutes les entreprises actives + diff
uv run jobwatch fetch --company sanofi   # une entreprise (nom ou token, sous-chaîne)
uv run jobwatch fetch --company X --min-interval 15.0  # pacing lent (WAF Workday)
uv run jobwatch fetch --company X --client curl-cffi    # force client libcurl (WAF)
uv run jobwatch export-csv [--status new] [--output jobs.csv]
uv run jobwatch report [--output report.html] [--all]   # rapport HTML filtré
uv run jobwatch serve [--port 8000] [--reload]          # interface web locale
```

Fichiers locaux ignorés par Git : `jobwatch.db` (base SQLite), `jobs.csv`,
`report.html`.

## 3. Avancement

| Phase | Contenu | Statut |
|---|---|---|
| 0 | uv init, structure src, ruff, pytest, pyproject expliqué | ✅ |
| 1 | Connecteurs Greenhouse + Ashby, companies.yaml, modèle Job, client HTTP, CLI | ✅ |
| 2 | Stockage SQLite, cycle de vie new/open/closed, diff entre runs, export CSV | ✅ |
| 3 | Connecteur Lever, Mistral (Ashby) et Aqemia ajoutés | ✅ |
| 4 | Connecteurs SmartRecruiters (Sobi) et Workable (Hugging Face, Ascendis) | ✅ |
| 5 | Filtres à la lecture (filters.yaml) + rapport HTML Jinja2 | ✅ |
| 6 | Connecteur Workday (7 entreprises) | ✅ |
| 6.5 | Interface web FastAPI (serveur local, filtres interactifs) | ✅ 2026-12-20 |
| 7 | Connecteur SuccessFactors (14 entreprises pharma/biotech) + expansion collecte | ✅ 2026-12-20 |
| 8 | GitHub Actions cron hebdo + notification | ⬜ |

Historique Git (du plus ancien au plus récent) : `2be96d3` P0, `1322610` 1.2,
`dd248a4` 1.3, `1a1956e` 1.4, `fbc0dbc` 2.1, `99f924e` 2.2, `187d134` P3,
`9eb1632` P4, `496f9e5`+`8e87cb3` 5.1, `09ac686` 5.2, `f0d3aee` P6,
`932f0f0` docs.
État au 2026-12-20 soir : **98 tests verts, ruff clean**, **~15 900 offres** en base locale
(dont **~11 500 pharma**, **~3 100 biotech**, **~1 300 tech**), **109 entreprises**
recensées dans companies.yaml (55 actives, 54 documentées pour future implémentation),
**89 offres** sélectionnées par les filtres.

**Derniers ajouts (commit `eb5a5f5`)** : Johnson & Johnson (1583 offres, inclut Janssen),
Abbott (2000+ offres, cap Workday), Ferring (91 offres), Mallinckrodt (documenté
active:false, URL 404 à corriger). Fetchs JnJ/Abbott lancés en arrière-plan.

## 4. Structure du projet

```
companies.yaml          # 28 entreprises : name, category, ats, token, active
filters.yaml            # filtres À LA LECTURE : mots-clés + localisation
pyproject.toml          # métadonnées, deps, config ruff/pytest, script `jobwatch`
src/jobwatch/
├── cli.py              # argparse : list-companies, fetch, export-csv, report, serve
├── config.py           # Company (pydantic) + load_companies(companies.yaml)
├── models.py           # Job (pydantic) + JobStatus = Literal[new, open, closed]
├── http_client.py      # HttpClient : UA, timeout 30s, retries backoff + Retry-After,
│                       #   throttle 1 req/s/hôte (paramétrable), get() et post()
├── storage.py          # Storage (SQLite) : runs, jobs, save_company_jobs → CompanyDiff,
│                       #   get_jobs(status), cycle de vie new/open/closed
├── filters.py          # Filters (motifs compilés en « mot entier »), keyword_match,
│                       #   location_match (règle ordonnée), select_jobs
├── report.py           # export_csv + render_report/generate_report (Jinja2)
├── server.py           # FastAPI : GET / (HTML), /api/jobs (JSON filtré),
│                       #   /api/companies, /api/categories, /api/locations
└── connectors/         # FETCHERS : ats → fetch_jobs(company, client) -> list[Job]
    ├── greenhouse.py   #   dict {jobs, meta} ; locations split ; et | ; metadata→remote
    ├── ashby.py        #   dict {jobs} ; location + secondaryLocations ; isRemote
    ├── lever.py        #   LISTE JSON nue ; createdAt en ms ; workplaceType
    ├── smartrecruiters.py # pagination offset/limit ; location.remote/hybrid
    ├── successfactors.py # GET /search/?startRow=N, HTML parsing (2 layouts:
    │                     #   tuiles <ul id="job-tile-list"> et tableau <table id="searchresults">)
    ├── workable.py     #   POST, pagination par curseur nextPage (clé token)
    └── workday.py      #   POST /wday/cxs/{tenant}/{site}/jobs, 20/page, token = URL
templates/
├── report.html.j2      # template Jinja2 (macros, auto-échappement)
└── index.html          # SPA vanilla JS : tableau offres + filtres interactifs
tests/
├── fixtures/           # réponses API RÉELLES allégées + README de provenance
│   └── successfactors/ # pages HTML réelles (servier, recordati, chiesi, leo_pharma,
│                       #   grunenthal, boehringer, idorsia, eisai, ema, octapharma)
├── helpers.py          # load_fixture, load_fixture_text, StubClient, StubTextClient,
│                       #   SequenceStubClient, SequenceStubTextClient
├── test_server.py      # tests API FastAPI (TestClient)
├── test_successfactors.py # tests connecteur SuccessFactors (2 layouts)
└── test_*.py           # 97 tests au total
```

## 5. Décisions de conception (ne pas défaire sans raison)

1. **Filtres appliqués À LA LECTURE** (pas à la collecte) : tout est stocké,
   `filters.yaml` ne fait que sélectionner la vue → critères évolutifs sans
   re-collecter. Choix validé par l'utilisateur.
2. **Cycle de vie des offres** : inconnue → `new` ; connue présente → `open` ;
   connue absente → `closed` (avec `closed_run_id`) ; réapparue → `open`.
   Clé primaire `(company, external_id)` = déduplication.
3. **Une entreprise dont le fetch échoue n'est PAS sauvegardée** : on ne déclare
   disparues que des offres qu'on a pu vérifier absentes (évite les fausses
   « closed » en cas de 429/panne). Testé.
4. **Token Workday = URL de base du site** (ex. `https://sanofi.wd3.myworkdayjobs.com/SanofiCareers`) ;
   le connecteur parse host/tenant/site. Pas de champs dédiés dans Company.
5. **remote = None pour « hybrid »** (Lever, Workable, SmartRecruiters) : ni full
   remote ni full présentiel ; à affiner dans les filtres si besoin.
6. **Motifs de filters.yaml = mots/expressions entières littéraux**, insensibles
   à la casse (lookarounds `(?<!\w)...(?!\w)` + `re.escape`, préférés à `\b`).
   « data science » ne matche pas « data scientist » → déclarer les variantes.
7. **Règle de localisation ordonnée** : 1. motif Europe → retenu ; 2. sinon motif
   US → exclu (même si remote) ; 3. sinon remote==True → retenu ; 4. sinon exclu.
8. **Fixtures = réponses API réelles**, jamais éditées pour arranger un test ;
   fixtures d'entreprises non suivies (palantir, runlaminar) étiquetées
   « structurelles » dans `tests/fixtures/README.md`.
9. **Terminaison de pagination Workday sur « page partielle »** (< 20 résultats),
   jamais sur le champ `total` (voir bug §7).
10. **Interface web = FastAPI + SPA vanilla JS** (ajouté le 2026-12-20) :
    serveur local `uv run jobwatch serve`, API JSON `/api/jobs` avec filtres
    (status, company, category, remote, location, q, view), frontend HTML/JS
    sans framework. Réutilise `storage.py` et `filters.py` existants.
    Pas de React/Vue — simplicité et pédagogie.
11. **Catégorie pharma/biotech/tech = jointure à la lecture** : la catégorie
    vient de `companies.yaml`, pas de la base SQLite. Le serveur charge les
    deux sources et croise au moment de la requête API.
12. **SuccessFactors = parsing HTML server-rendered** (pas d'API JSON) :
    `GET /search/?locale=en_US&startRow={offset}` retourne du HTML avec les
    offres. Deux layouts détectés automatiquement : tuiles (`<ul id="job-tile-list">`)
    et tableau (`<table id="searchresults">`). L'endpoint AJAX `/services/` est
    interdit par robots.txt → non utilisé.
13. **Flag `--min-interval` sur `fetch`** : permet de ralentir le pacing pour
    les hôtes derrière WAF (ex. `--min-interval 15.0` pour Workday).
14. **curl_cffi pour Workday** (ajouté le 2026-12-20, validé utilisateur) :
    le WAF Cloudflare de Workday bloque le fingerprint TLS de Python/httpx.
    `CurlCffiClient` utilise libcurl avec `impersonate="chrome"` pour présenter
    un fingerprint TLS navigateur. Flag `--client auto|httpx|curl-cffi` sur
    `fetch` ; en mode `auto`, curl-cffi est utilisé si une entreprise Workday
    est dans la liste. Décision éthique documentée : l'API est publique, le
    robots.txt autorise les chemins, pas d'auth/captcha contourné — mais on
    imite un navigateur pour passer le WAF anti-bot.

## 6. Entreprises suivies (109) et statut de vérification

| Entreprise | ATS | Token | Offres | Note |
|---|---|---|---|---|
| Anthropic | greenhouse | `anthropic` | 727 | |
| Isomorphic Labs | greenhouse | `isomorphiclabs` | 39 | |
| Ultragenyx | greenhouse | `ultragenyxpharmaceutical` | 7 | |
| Kyowa Kirin | greenhouse | `kyowakirinusa90` | 19 | entité US ; offre UE introuvable |
| Bioptimus | greenhouse | `bioptimus8` | 2 | board UE |
| Owkin | ashby | `owkin` | 8 | pas Greenhouse ! |
| Mistral AI | ashby | `mistral.ai` | 294 | pas Lever ! |
| Aqemia | lever | `aqemia.com` | 0 | board vide au 2026-12-19 |
| Sobi | smartrecruiters | `Sobi` | 84 | voir arbitrage robots.txt §8 |
| Hugging Face | workable | `huggingface` | 5 | |
| Ascendis Pharma | workable | `ascendis-pharma` | 70 | |
| Sanofi | workday | `https://sanofi.wd3.myworkdayjobs.com/SanofiCareers` | 1147 | ✅ fetch 2026-12-20 via curl_cffi |
| Biogen | workday | `https://biibhr.wd3.myworkdayjobs.com/external` | 233 | ✅ fetch réel 2026-12-20 |
| argenx | workday | `https://argenx.wd3.myworkdayjobs.com/External_Careers` | 179 | URLs corrigées (bug §7.7) |
| AstraZeneca | workday | `https://astrazeneca.wd3.myworkdayjobs.com/Careers` | 1385 | ✅ fetch 2026-12-20 via curl_cffi |
| Takeda | workday | `https://takeda.wd3.myworkdayjobs.com/External` | 0 | 422 (problème tenant/site, pas WAF) |
| Ipsen | workday | `https://ipsen.wd103.myworkdayjobs.com/Ipsen_Careers` | 233 | ✅ fetch 2026-12-20 via curl_cffi |
| Pfizer | workday | `https://pfizer.wd1.myworkdayjobs.com/PfizerCareers` | 531 | ✅ fetch 2026-12-20 via curl_cffi |
| Novartis | workday | `https://novartis.wd3.myworkdayjobs.com/Novartis_Careers` | 875 | ✅ fetch 2026-12-20 via curl_cffi |
| Eli Lilly | workday | `https://lilly.wd115.myworkdayjobs.com/LLY` | 789 | ✅ fetch 2026-12-20 via curl_cffi |
| Amgen | workday | `https://amgen.wd1.myworkdayjobs.com/Careers` | 1624 | ✅ fetch 2026-12-20 via curl_cffi |
| Merck & Co (MSD) | workday | `https://msd.wd5.myworkdayjobs.com/SearchJobs` | 766 | ✅ fetch 2026-12-20 via curl_cffi |
| GSK | workday | `https://gsk.wd5.myworkdayjobs.com/GSKCareers` | 768 | ✅ fetch 2026-12-20 via curl_cffi |
| Regeneron | workday | `https://regeneron.wd1.myworkdayjobs.com/Careers` | 714 | ✅ fetch 2026-12-20 via curl_cffi |
| Bristol Myers Squibb | workday | `https://bristolmyerssquibb.wd5.myworkdayjobs.com/BMS` | 685 | ✅ fetch 2026-12-20 via curl_cffi |
| Roche | workday | `https://roche.wd3.myworkdayjobs.com/ROG-A2O-GENE` | 286 | ✅ fetch 2026-12-20 (site Gene Tx) ; Phenom sur careers.roche.com |
| Pierre Fabre | workday | `https://pierrefabre.wd3.myworkdayjobs.com/External_Career_Site` | 267 | ✅ fetch 2026-12-20 via curl_cffi |
| Vertex | workday | `https://vrtx.wd501.myworkdayjobs.com/Vertex_Careers` | 249 | ✅ fetch 2026-12-20 via curl_cffi |
| Moderna | workday | `https://modernatx.wd1.myworkdayjobs.com/M_tx` | 235 | ✅ fetch 2026-12-20 via curl_cffi |
| Gilead | workday | `https://gilead.wd1.myworkdayjobs.com/gileadcareers` | 380 | ⚠️ fetch interrompu 2026-12-20, à relancer |
| Menarini | workday | `https://menarini.wd103.myworkdayjobs.com/Menarini_Global_Careers` | 120 | ⚠️ fetch interrompu 2026-12-20, à relancer |
| Neurocrine | workday | `https://neurocrine.wd5.myworkdayjobs.com/Neurocrinecareers` | 127 | ✅ fetch 2026-12-20 via curl_cffi |
| Johnson & Johnson | workday | `https://jj.wd5.myworkdayjobs.com/JJ` | 1583 | ✅ vérifié 2026-12-20, fetch en arrière-plan (inclut Janssen) |
| Abbott | workday | `https://abbott.wd5.myworkdayjobs.com/abbottcareers` | 2000+ | ✅ vérifié 2026-12-20, fetch en arrière-plan (cap Workday) |
| Ferring | workday | `https://ferring.wd3.myworkdayjobs.com/Ferring` | 91 | ✅ fetch 2026-12-20 via curl_cffi |
| Novo Nordisk | successfactors | `careers.novonordisk.com` | 590 | ✅ fetch 2026-12-20 (layout tableau) |
| Astellas | successfactors | `careers.astellas.com` | 54 | ✅ fetch 2026-12-20 (layout tableau) |
| Dompé | successfactors | `careers.dompe.com` | 9 | ✅ fetch 2026-12-20 (layout tableau) |
| AbbVie | smartrecruiters | `AbbVie` | 2103 | ✅ fetch 2026-12-20 (plus grosse entreprise en volume) |
| Servier | successfactors | `jobs.servier.com` | 150 | ✅ layout tuiles, 30/page |
| Chiesi | successfactors | `careers.chiesi.com` | 133 | ✅ layout tableau, 25/page |
| Recordati | successfactors | `careers.recordati.com` | 60 | ✅ layout tuiles, 20/page |
| LEO Pharma | successfactors | `jobs.leo-pharma.com` | 72 | ✅ layout tableau |
| Grünenthal | successfactors | `careers.grunenthal.com` | 43 | ✅ layout tableau |
| Boehringer Ingelheim | successfactors | `jobs.boehringer-ingelheim.com` | 325 | ✅ layout tuiles (620 annoncées, 325 capturées) |
| Idorsia | successfactors | `careers.idorsia.com` | 7 | ✅ layout tableau |
| Eisai | successfactors | `careers.eisai.net` | 7 | ✅ layout tuiles, locations vides (structure différente) |
| EMA | successfactors | `careers.ema.europa.eu` | 3 | ✅ layout tableau, Agence Europ. du Médicament |
| Octapharma | successfactors | `careers.octapharma.com` | 56 | ✅ layout tableau, site à Lingolsheim (FR) |

Non ajoutés (décisions utilisateur ou techniques) : **DeepMind** (écarté, voir §8),
**Alexion** (site `Alexion` sur le tenant astrazeneca.wd3, endpoint non testé),
**NVIDIA** (ATS pas encore cherché), **InstaDeep** (WordPress, reporté),
**Daiichi Sankyo / STADA / B. Braun** (SuccessFactors mais recherche AJAX,
endpoint `/services/` interdit par robots.txt), **Bayer** (frontend Paradox/Olivia
+ backend Workday, documenté `active: false`), **Roche / Merck KGaA / UCB /
Organon / Siemens / Thermo Fisher** (Phenom People, API nécessite CSRF + session —
connecteur non implémenté, documentés `active: false`), **Takeda Avature**
(alternative au Workday 422, documenté `active: false`), **~30 entreprises
"unknown"** (URLs careers à déterminer, documentées `active: false` dans
companies.yaml), **Mallinckrodt** (URL Workday 404, documenté `active: false`).

**Méthode de découverte d'un tenant Workday** : page Careers → URL
`https://{tenant}.wd{N}.myworkdayjobs.com/{locale}/{site}` → tenant = préfixe du
sous-domaine, site = segment après la locale (ignorée), endpoint =
`POST /wday/cxs/{tenant}/{site}/jobs`, corps
`{"appliedFilers":[],"limit":20,"offset":0,"searchText":""}` (limit max 20).

## 7. Bugs attrapés en conditions réelles (leçons)

1. **Workday `total=0` sur les pages suivantes** → terminaison de pagination
   prématurée silencieuse (40 offres au lieu de 179). Corrigé : terminaison sur
   page partielle ; test de régression `test_pagination_continues_despite_total_zero`.
2. **Filtre CLI `--company` en égalité exacte** au lieu de sous-chaîne
   (« mistral » ne matchait pas « Mistral AI », silence trompeur). Corrigé :
   `select_companies()` + message si aucun match + tests.
3. **Mot-clé « ai » trop large** : 63/81 sélections = rôles commerciaux
   (« Applied AI Architect »). Retiré après essai à blanc ; suggestions
   commentées dans filters.yaml (`ai scientist`, `project manager` à ajouter
   si souhaité — « project manager » n'est pas dans les include).
4. **`model_copy(update=...)` de pydantic ne revalide pas** les types : passer
   de vrais objets (datetime), pas des chaînes ISO.
5. **`boards-api.eu.greenhouse.io` n'existe pas** (NXDOMAIN) : l'API Greenhouse
   unique sert US+UE. De même, les slugs/ATS indiqués au départ étaient souvent
   faux (Mistral=Ashby, Owkin=Ashby, Biogen=Workday, DeepMind=Google Careers).
   D'où la règle : toujours vérifier réellement avant de coder.
6. **WAF Workday (Cloudflare)** : 429 après ~2-3 requêtes rapprochées, cooldown
   de plusieurs minutes ; pages de maintenance possibles. Le backoff client
   (1/2/4 s) ne « traverse » pas ces cooldowns → échec propre, données préservées.
   Pour la phase 8, envisager un pacing plus lent pour Workday.
   **Constat 2026-12-20** : le WAF semble par-hôte (pas par-IP) — on peut fetcher
   plusieurs tenants Workday en parallèle. Biogen a réussi avec `--min-interval 15.0`
   (233 offres) ; Sanofi/AZ/argenx ont échoué en 429 même à 10s d'intervalle.
7. **URLs Workday sans segment site** (bug critique, corrigé le 2026-12-20) :
   `externalPath` returned par l'API Workday ne contient PAS le segment site.
   L'URL était construite `https://{host}{externalPath}` au lieu de
   `https://{host}/{site}{externalPath}` → **tous les liens Workday retournaient 404**.
   Corrigé dans `workday.py` (`_to_job` reçoit maintenant `site`) + test de
   non-régression `test_url_includes_site_segment` + 179 URLs argenx réparées
   directement en base SQLite.
8. **Pagination SuccessFactors en boucle infinie** (corrigé le 2026-12-20) :
   pour le layout tableau, `total` vaut None et la condition de terminaison
   ne se déclenchait jamais. Corrigé : arrêt sur page partielle (< précédent),
   détection de pages dupliquées (même premier external_id), garde-fou offset > 10000.
9. **WAF Workday = fingerprinting TLS, pas rate limiting** (résolu le 2026-12-20) :
   le blocage 429 de Cloudflare sur Workday n'est PAS dû au volume de requêtes
   mais au **fingerprint TLS** du client HTTP Python (httpx). Documenté par
   d'autres projets open-source (job-hunting-copilot#139, Job_Application_Bot#313) :
   Node.js fetch est bloqué, curl passe avec les mêmes headers. Solution :
   **curl_cffi** (bibliothèque Python utilisant libcurl) avec `impersonate="chrome"`.
   Intégré via `CurlCffiClient` dans `http_client.py` + flag `--client` sur `fetch`.
   Résultat : Sanofi (1147), AstraZeneca (1385), Ipsen (233), Pfizer (531)
   récupérées avec pacing 2s (au lieu de 15s+ et échecs 429).

## 8. Arbitrages robots.txt / CGU (documentés)

- **DeepMind : EXCLU du projet.** Google Careers (propriétaire), et le robots.txt
  de google.com contient `Disallow: /about/careers/applications/jobs/results`.
- **SmartRecruiters (Sobi) : UTILISÉ**, choix utilisateur documenté : le robots.txt
  de `api.smartrecruiters.com` dit `Disallow: /` pour `*`, mais la documentation
  officielle désigne l'endpoint Posting API comme **public par design, sans
  authentification**. Le choix et ses raisons sont écrits dans le connecteur.
- **Workday** : robots.txt par site favorable (ex. `Allow: /SanofiCareers/`).
- **Workable** : robots.txt autorise (Disallow vide). Endpoint POST non documenté
  rétro-ingénieré depuis le bundle JS du frontend (méthode réutilisée pour Workday).
- **Lever** : robots.txt `Allow: /` + `Crawl-delay: 1` (conforme à notre 1 req/s).
- **SuccessFactors** (14 entreprises) : robots.txt **identique sur tous les tenants**
  vérifiés (Servier, Chiesi, Recordati, LEO Pharma, Grünenthal, Boehringer, Idorsia,
  Eisai, EMA, Octapharma, Daiichi Sankyo, STADA, B. Braun, Lupin, Cipla, Sun Pharma) :
  `Disallow: /services/` (endpoint AJAX de pagination), mais `/search/` et `/job/`
  sont **autorisés**. On utilise `GET /search/?locale=en_US&startRow={offset}`
  (HTML server-rendered, pas l'API AJAX).
- **Phenom People** (Roche, Merck KGaA) : robots.txt autorise la recherche, mais
  l'API nécessite CSRF token + session cookie + headers spécifiques. **Écarté** :
  pas de navigateur headless dans le projet, rétro-ingénierie trop complexe.
- **Bayer** (jobs.bayer.com) : robots.txt très permissif (juste `Sitemap:`).
  Frontend Paradox/Olivia avec données JSON embarquées dans `window.__PRELOAD_STATE__`
  (444 offres, 10/page). Backend = Workday (`bayer.wd103.myworkdayjobs.com`).
  **Non implémenté** : complexe (double ATS), à revoir si besoin.

## 9. Limites connues / à calibrer

- **Lieux Workday français absents de filters.yaml** : « Verna » (site Sanofi
  près de Montpellier), « Germany - Field », « Gent, Belgium »… Après un
  `fetch --company sanofi`, refaire un essai à blanc des filtres et ajouter les
  noms de sites français réels dans `europe_patterns` (sinon des offres
  françaises sont exclues par la règle 4).
- **Règle 3 de localisation** : un remote sans indice US ni Europe (ex.
  « Remote - Canada ») est retenu. Pour affiner : ajouter des motifs
  (ex. « canada ») dans `us_patterns` ou créer une liste « autres Amériques ».
- **Workday `posted_at` souvent None** : `startDate` absent chez certains
  tenants, `postedOn` = texte relatif (« Posted Today ») non parsé en v1.
  Amélioration possible : parser le texte relatif.
- **Workday `locationsText`** parfois « 2 Locations » sans détail (argenx) :
  conservé tel quel ; le détail n'existe que sur la page de l'offre.
- **remote=None chez Greenhouse** sans metadata (ex. Bioptimus « Paris / Remote
  EU » dans location.name non exploité) — heuristique à affiner si besoin.
- **Takeda** : erreur 422 (pas un problème WAF) — le tenant/site dans le token
  est peut-être incorrect. À investiguer : vérifier l'URL careers réelle de Takeda.
- **SuccessFactors Eisai** : locations vides dans le parsing (structure HTML
  légèrement différente des autres tenants). À affiner si besoin.
- **SuccessFactors Boehringer** : 325 offres capturées sur 620 annoncées
  (aria-rowcount). Pagination partielle — à investiguer.
- **SuccessFactors** : pas de département ni remote dans le listing HTML.
  Les locations sont au format « Ville, CC, postal » (ex. « GIF-SUR-YVETTE, FR, 91190 »).
- **Essai à blanc filtres** au 2026-12-20 : 57 offres sélectionnées sur 5819,
  toutes on-target (dont 4 offres Ipsen à Paris : VP Global Asset Lead,
  Medical Lead Oncologie, Regulatory Data Management, stage CMC Regulatory).

## 10. Prochaines étapes concrètes

### Calibrage filtres (prioritaire)
- Refaire l'essai à blanc avec les ~2520 offres actuelles : compter les offres
  sélectionnées, **lire les titres** pour vérifier que les filtres correspondent
  toujours aux critères. Ajouter les lieux français réels dans `europe_patterns`
  (ex. « Lingolsheim », « Verna », « Gif-sur-Yvette », « Suresnes », « Biberach »).

### Workday (résolu via curl_cffi le 2026-12-20)
- Sanofi (1147), AstraZeneca (1385), Ipsen (233), Pfizer (531), Novartis (875),
  Eli Lilly (789), Amgen (1624), MSD (766), GSK (768), Regeneron (714), BMS (685),
  Roche (286), Pierre Fabre (267), Vertex (249), Moderna (235), Neurocrine (127),
  JnJ (1583), Abbott (2000+), Ferring (91) : ✅ récupérées ou en cours.
- **Gilead (380) et Menarini (120)** : fetchs interrompus le 2026-12-20 soir, à relancer.
- **Takeda** : erreur 422, investiguer le token (tenant/site peut-être incorrect).
  Alternative : Avature sur jobs.takeda.com (connecteur non implémenté).
- **Mallinckrodt** : URL Workday 404, à corriger.

### Phase 8 — automatisation
1. Créer le dépôt GitHub **PRIVÉ** sur le compte personnel de l'utilisateur
   (guidé), ajouter le remote `origin`, pousser.
2. GitHub Actions : cron hebdo, `uv sync` + `fetch` + `report`, base SQLite et
   rapport conservés comme **artefacts** (le dépôt reste privé).
3. Notification des nouvelles offres : proposer les options à l'utilisateur
   (issue GitHub, e-mail) — trancher avec lui.
4. Prévoir le pacing Workday (WAF) : fetch long, `--min-interval 15.0` minimum
   pour les hôtes Workday.

### Améliorations UI possibles
- Favoris/étoiles sur les offres
- Notes par offre
- Tri par colonnes
- Pagination côté serveur (actuellement tout est chargé)
- Mode sombre
- Détecter et afficher les offres « closes » différemment

### Sources restantes (phase 7 résiduel)
- **InstaDeep** : WordPress, board JS, pas d'API publique identifiée.
- **Astellas** : chercher un flux RSS Avature.
- **Novartis, Lundbeck** : tableaux HTML en dernier recours.
- **Phenom People** (Roche, Merck KGaA) : API complexe (CSRF + session), écarté
  sauf si navigateur headless autorisé.
- **Bayer** : JSON embarqué dans `__PRELOAD_STATE__` + backend Workday.

## 11. Notes pour l'assistant d'une nouvelle session

- Lire ce fichier, puis `README.md` (état des phases, concepts appris) et
  `tests/fixtures/README.md` (provenance des fixtures).
- Vérifier l'état réel avant d'affirmer quoi que ce soit :
  `uv run pytest -q && uv run ruff check && git log --oneline`.
- Respecter les règles de collaboration du §1 (explications, incréments avec
  arrêt pour validation, vérification réelle avant tout connecteur, règles
  réseau, respect robots.txt/CGU).
- L'utilisateur valide les décisions de conception une par une (exemples de
  questions déjà tranchées : filtres à la lecture, token Workday en URL,
  retrait du mot-clé « ai », entreprises Workday à ajouter). Ne pas ré-ouvrir
  ces décisions sans nouveau élément.
- Le scratchpad de session précédente contenait `jobwatch/progress.md` et
  `jobwatch/endpoint-verification.md` ; ce document les remplace comme source
  de vérité durable (versionné dans le dépôt).
