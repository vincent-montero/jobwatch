# Fixtures de test — provenance

Toutes les fixtures sont des **réponses réelles d'API**, capturées le 2026-12-19,
allégées pour rester lisibles (nombre d'offres limité, descriptions HTML tronquées
ou retirées). Elles ne doivent jamais être éditées à la main pour « arranger » un test :
si le parsing échoue sur une fixture réelle, c'est le connecteur qu'il faut corriger.

## greenhouse/ — API `boards-api.greenhouse.io/v1/boards/{token}/jobs`

Réponses réelles des entreprises suivies (format `{jobs: [...], meta: ...}`,
clé `_fixture_note` ajoutée, ignorée par le connecteur) :
- `anthropic.json`, `isomorphiclabs.json`, `ultragenyxpharmaceutical.json`,
  `kyowakirinusa90.json`, `bioptimus8.json` : 2 premières offres chacune.

## ashby/ — API `api.ashbyhq.com/posting-api/job-board/{token}`

- `owkin.json` : 2 premières offres du board suivi `owkin`.
- `mistral.ai.json` : 2 premières offres (sur 294) du board suivi `mistral.ai`.

## lever/ — API `api.lever.co/v0/postings/{slug}?mode=json`

Format réel : **liste JSON nue** (pas de pagination).
- `aqemia.com.json` : réponse réelle du board **suivi** `aqemia.com` — liste **vide**,
  le board n'avait aucune offre active au 2026-12-19. Cas réel « fetch qui renvoie [] ».
- `palantir.json`, `runlaminar.json` : réponses réelles de boards **NON suivis**,
  utilisées comme fixtures *structurelles* pour tester le parsing (2 offres chacune,
  descriptions retirées). Ces entreprises ne sont pas dans companies.yaml.

## smartrecruiters/ — API `api.smartrecruiters.com/v1/companies/{id}/postings`

- `sobi.json` : réponse réelle du board **suivi** Sobi (2 offres sur 83, `totalFound`
  conservé réel). Pagination offset/limit testée avec un stub à réponses séquencées.

## workable/ — API `apply.workable.com/api/v3/accounts/{slug}/jobs` (POST)

Endpoint non documenté, rétro-ingénieré depuis le frontend. Pagination par curseur
(`nextPage` renvoyé dans le corps sous la clé `token`).
- `huggingface.json` : board **suivi**, 2 offres sur 5 (page unique).
- `ascendis-pharma.json` : board **suivi**, 2 offres sur 70, `nextPage` retiré
  volontairement (test mono-page).
- `ascendis-pharma-page2.json` : vraie page 2 obtenue avec le curseur de la page 1
  (1 offre, `nextPage` retiré pour terminer la pagination dans le test).

## workday/ — API `POST {host}/wday/cxs/{tenant}/{site}/jobs`

Endpoint non documenté (frontend myworkdayjobs.com). Pagination offset/limit
(20/page max), `total` dans la réponse. Token companies.yaml = URL de base du site.
- `sanofi.json` : board **suivi** Sanofi, 2 offres sur 1160 (startDate présent).
- `biogen.json` : board **suivi** Biogen, 2 offres sur 233 (startDate absent).
- `argenx.json` : board **suivi** argenx, 2 offres sur 179 (locationsText « 2 Locations »).
- `astrazeneca.json` : board **suivi** AstraZeneca, 2 offres sur 1373.
- Takeda (maintenance), Ipsen et Pfizer (429 WAF) : pas de fixture à la vérification
  du 2026-12-19 ; endpoints à retester.

## successfactors/ — GET `https://{host}/search/?locale=en_US&startRow={offset}`

Pages de recherche HTML réelles (server-rendered), capturées le 2026-12-20.
Deux thèmes HTML : **tuiles** (`<ul id="job-tile-list">`) pour Servier/Recordati,
**tableau** (`<table id="searchresults">`) pour Chiesi/LEO Pharma.
Pagination par paramètre `startRow` (offset en nombre d'offres).
robots.txt identique sur les 4 tenants : `/search/` et `/job/` autorisés,
`/services/` (endpoint AJAX) interdit — non utilisé.
- `servier_page1.html` : page 1 réelle (30 offres sur 249), layout tuiles.
- `recordati_page1.html` : page 1 réelle (20 offres sur 89), layout tuiles.
- `chiesi_page1.html` : page 1 réelle (25 offres), layout tableau.
- `leo_pharma_page1.html` : page 1 réelle, layout tableau.
