# jobwatch — Journal de projet & passation de session

> Document de reprise : lire ce fichier en premier dans une nouvelle session.
> Dernière mise à jour : 2026-12-19 (fin de phase 6).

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
- Dépendances runtime : **httpx**, **pydantic**, **PyYAML**, **Jinja2**.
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
uv run jobwatch export-csv [--status new] [--output jobs.csv]
uv run jobwatch report [--output report.html] [--all]   # rapport HTML filtré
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
| 7 | Sources moins structurées (InstaDeep, RSS Astellas, SuccessFactors, HTML) | ⬜ prochaine |
| 8 | GitHub Actions cron hebdo + notification | ⬜ |

Historique Git (du plus ancien au plus récent) : `2be96d3` P0, `1322610` 1.2,
`dd248a4` 1.3, `1a1956e` 1.4, `fbc0dbc` 2.1, `99f924e` 2.2, `187d134` P3,
`9eb1632` P4, `496f9e5`+`8e87cb3` 5.1, `09ac686` 5.2, `f0d3aee` P6.
État au 2026-12-19 : **72 tests verts, ruff clean**, ~1430 offres en base locale.

## 4. Structure du projet

```
companies.yaml          # 18 entreprises : name, category, ats, token, active
filters.yaml            # filtres À LA LECTURE : mots-clés + localisation
pyproject.toml          # métadonnées, deps, config ruff/pytest, script `jobwatch`
src/jobwatch/
├── cli.py              # argparse : list-companies, fetch, export-csv, report
├── config.py           # Company (pydantic) + load_companies(companies.yaml)
├── models.py           # Job (pydantic) + JobStatus = Literal[new, open, closed]
├── http_client.py      # HttpClient : UA, timeout 30s, retries backoff + Retry-After,
│                       #   throttle 1 req/s/hôte, get() et post() via _request()
├── storage.py          # Storage (SQLite) : runs, jobs, save_company_jobs → CompanyDiff,
│                       #   get_jobs(status), cycle de vie new/open/closed
├── filters.py          # Filters (motifs compilés en « mot entier »), keyword_match,
│                       #   location_match (règle ordonnée), select_jobs
├── report.py           # export_csv + render_report/generate_report (Jinja2)
└── connectors/         # FETCHERS : ats → fetch_jobs(company, client) -> list[Job]
    ├── greenhouse.py   #   dict {jobs, meta} ; locations split ; et | ; metadata→remote
    ├── ashby.py        #   dict {jobs} ; location + secondaryLocations ; isRemote
    ├── lever.py        #   LISTE JSON nue ; createdAt en ms ; workplaceType
    ├── smartrecruiters.py # pagination offset/limit ; location.remote/hybrid
    ├── workable.py     #   POST, pagination par curseur nextPage (clé token)
    └── workday.py      #   POST /wday/cxs/{tenant}/{site}/jobs, 20/page, token = URL
templates/report.html.j2 # template Jinja2 (macros, auto-échappement)
tests/
├── fixtures/           # réponses API RÉELLES allégées + README de provenance
├── helpers.py          # load_fixture, StubClient, SequenceStubClient (pagination)
└── test_*.py           # 72 tests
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

## 6. Entreprises suivies (18) et statut de vérification

| Entreprise | ATS | Token | Offres constatées | Note |
|---|---|---|---|---|
| Anthropic | greenhouse | `anthropic` | 726 | |
| Isomorphic Labs | greenhouse | `isomorphiclabs` | 39 | |
| Ultragenyx | greenhouse | `ultragenyxpharmaceutical` | 7 | |
| Kyowa Kirin | greenhouse | `kyowakirinusa90` | 19 | entité US ; offre UE introuvable |
| Bioptimus | greenhouse | `bioptimus8` | 2 | board UE |
| Owkin | ashby | `owkin` | 8 | pas Greenhouse ! |
| Mistral AI | ashby | `mistral.ai` | 294 | pas Lever ! |
| Aqemia | lever | `aqemia.com` | 0 | board vide au 2026-12-19 |
| Sobi | smartrecruiters | `Sobi` | 83 | voir arbitrage robots.txt §8 |
| Hugging Face | workable | `huggingface` | 5 | |
| Ascendis Pharma | workable | `ascendis-pharma` | 70 | |
| Sanofi | workday | `https://sanofi.wd3.myworkdayjobs.com/SanofiCareers` | 1160 | vérifié |
| Biogen | workday | `https://biibhr.wd3.myworkdayjobs.com/external` | 233 | vérifié |
| argenx | workday | `https://argenx.wd3.myworkdayjobs.com/External_Careers` | 179 | fetch réel 179/179 ✅ |
| AstraZeneca | workday | `https://astrazeneca.wd3.myworkdayjobs.com/Careers` | 1373 | vérifié |
| Takeda | workday | `https://takeda.wd3.myworkdayjobs.com/External` | ? | **instance en maintenance** au 2026-12-19, à retester |
| Ipsen | workday | `https://ipsen.wd103.myworkdayjobs.com/Ipsen_Careers` | ? | 429 WAF à la vérif, à retester |
| Pfizer | workday | `https://pfizer.wd1.myworkdayjobs.com/PfizerCareers` | ? | 429 WAF à la vérif, à retester |

Non ajoutés (décisions utilisateur) : **DeepMind** (écarté, voir §8), **Alexion**
(site `Alexion` sur le tenant astrazeneca.wd3, URL identifiée, endpoint non testé),
**NVIDIA** (ATS pas encore cherché), **InstaDeep** (reporté phase 7).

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
- **Takeda / Ipsen / Pfizer** : à retester (`uv run jobwatch fetch --company X`).
- **Essai à blanc filtres** au 2026-12-19 : 18 offres sélectionnées sur 1253
  (avant l'ajout Workday), toutes on-target.

## 10. Prochaines étapes concrètes

### Phase 7 — sources moins structurées (prochaine)
1. **InstaDeep** : site WordPress, board d'offres chargé en JS, pas d'API
   publique identifiée. Explorer l'API interne (méthode bundle JS comme
   Workable/Workday) en vérifiant robots.txt d'abord.
2. **Astellas** : chercher un flux RSS Avature avant tout parsing HTML.
3. **SAP SuccessFactors** : Servier, Chiesi, Recordati, Daiichi Sankyo,
   LEO Pharma, Alnylam, Grünenthal (careers.grunenthal.com). Chercher RSS/sitemap
   d'abord.
4. **Tableaux HTML** : Novartis, Lundbeck — en dernier recours (parsing HTML).
5. Pour chaque source : vérifier réellement l'endpoint, montrer la structure,
   fixture, robots.txt, PUIS coder. Une entrée `companies.yaml` par entreprise.

### Phase 8 — automatisation
1. Créer le dépôt GitHub **PRIVÉ** sur le compte personnel de l'utilisateur
   (guidé), ajouter le remote `origin`, pousser.
2. GitHub Actions : cron hebdo, `uv sync` + `fetch` + `report`, base SQLite et
   rapport conservés comme **artefacts** (le dépôt reste privé).
3. Notification des nouvelles offres : proposer les options à l'utilisateur
   (issue GitHub, e-mail) — trancher avec lui.
4. Prévoir le pacing Workday (WAF) : fetch long, éventuellement min_interval
   plus grand pour les hôtes Workday.

### Calibrage continu
- Après chaque nouveau fetch d'une grosse entreprise, refaire l'essai à blanc :
  compter les offres sélectionnées, **lire les titres** pour vérifier que les
  filtres correspondent toujours aux critères (c'est ainsi qu'a été repéré le
  mot-clé « ai » trop large).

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
