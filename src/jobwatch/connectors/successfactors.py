"""Connecteur SAP SuccessFactors.

Endpoint : GET https://{host}/search/?locale=en_US&startRow={offset}
Réponse : HTML server-rendered contenant les offres d'emploi.

Deux thèmes HTML constatés (vérifié le 2026-12-20 sur 4 tenants) :
- Tuiles (Servier, Recordati) : <ul id="job-tile-list"> contenant des
  <li class="job-tile"> avec data-url, jobTitle-link, section-date-value,
  desktop-section-location.
- Tableau (Chiesi, LEO Pharma) : <table id="searchresults"> contenant des
  <tr class="data-row"> avec jobTitle-link, jobLocation, jobDate.

Pagination : paramètre startRow (offset en nombre d'offres). La taille de page
varie selon le tenant (30 pour Servier, 20 pour Recordati, 25 pour Chiesi).
On détecte la fin quand une page renvoie moins d'offres que la précédente,
ou quand on a atteint aria-rowcount (layout tuiles) ou le nombre total de
lignes (layout tableau).

robots.txt (identique sur les 4 tenants) : /search/ et /job/ sont autorisés,
/services/ (endpoint AJAX de pagination) est interdit — on ne l'utilise pas.

Le token de companies.yaml est le host, ex. « jobs.servier.com » ou
« https://jobs.servier.com ».

Données disponibles dans le listing : titre, lieu (ville, code pays, code
postal), date de publication, URL. Pas de département ni de remote.
"""

import re
from datetime import UTC, datetime
from urllib.parse import urlparse

from jobwatch.config import Company
from jobwatch.http_client import HttpClient
from jobwatch.models import Job

# --- Parsing du token ---


def _parse_token(token: str) -> str:
    """Extrait le host d'un token SuccessFactors.

    Ex. « jobs.servier.com » ou « https://jobs.servier.com » -> « jobs.servier.com ».
    """
    parsed = urlparse(token if token.startswith("http") else f"https://{token}")
    host = parsed.netloc or parsed.path.split("/")[0]
    if not host:
        raise ValueError(f"Token SuccessFactors invalide : {token!r}")
    return host


# --- Fetch principal ---


def fetch_jobs(company: Company, client: HttpClient) -> list[Job]:
    """Récupère toutes les offres (toutes les pages) et les normalise en Job."""
    host = _parse_token(company.token)
    jobs: list[Job] = []
    offset = 0
    prev_count = 0
    prev_first_id: str | None = None

    while True:
        url = f"https://{host}/search/?locale=en_US&startRow={offset}"
        html = client.get(url).text
        page_jobs, total = _parse_search_page(html, host, company.name)

        if not page_jobs:
            break

        # Protection : si la page renvoie les mêmes offres que la précédente
        # (pagination ignorée par le serveur), on s'arrête.
        first_id = page_jobs[0].external_id
        if first_id == prev_first_id:
            break

        jobs.extend(page_jobs)

        # Terminaison :
        # 1. Layout tuiles : aria-rowcount donne le total -> on s'arrête quand atteint.
        if total is not None and len(jobs) >= total:
            break
        # 2. Layout tableau (total=None) : on s'arrête quand la page courante
        #    renvoie moins d'offres que la précédente (dernière page partielle).
        if total is None and prev_count > 0 and len(page_jobs) < prev_count:
            break
        # 3. Garde-fou anti-boucle infinie.
        if offset > 10000:
            break

        prev_count = len(page_jobs)
        prev_first_id = first_id
        offset += len(page_jobs)

    return jobs


# --- Détection et parsing du layout ---


def _parse_search_page(
    html: str, host: str, company_name: str
) -> tuple[list[Job], int | None]:
    """Détecte le layout (tuiles ou tableau) et parse les offres de la page.

    Retourne (liste des Jobs, total_offres_ou_None).
    """
    # Layout tuiles : <ul id="job-tile-list">
    if 'id="job-tile-list"' in html:
        return _parse_tile_layout(html, host, company_name)
    # Layout tableau : <table id="searchresults">
    if 'id="searchresults"' in html:
        return _parse_table_layout(html, host, company_name)
    # Aucun layout reconnu : page vide ou erreur.
    return [], None


def _parse_tile_layout(html: str, host: str, company_name: str) -> tuple[list[Job], int | None]:
    """Parse le layout « tuiles » (Servier, Recordati)."""
    # Extraire uniquement le <ul id="job-tile-list"> pour éviter les tuiles parasites.
    ul_match = re.search(r'<ul id="job-tile-list".*?</ul>', html, re.DOTALL)
    if not ul_match:
        return [], None
    ul_html = ul_match.group(0)

    # Nombre total d'offres (toutes pages confondues).
    total_match = re.search(r'aria-rowcount="(\d+)"', ul_html)
    total = int(total_match.group(1)) if total_match else None

    tiles = re.findall(r'<li class="job-tile.*?</li>', ul_html, re.DOTALL)
    jobs = []
    for tile in tiles:
        job = _parse_tile(tile, host, company_name)
        if job:
            jobs.append(job)
    return jobs, total


def _parse_tile(tile_html: str, host: str, company_name: str) -> Job | None:
    """Extrait un Job d'une tuile HTML (layout tuiles)."""
    # URL relative dans data-url.
    url_match = re.search(r'data-url="([^"]+)"', tile_html)
    if not url_match:
        return None
    url_path = url_match.group(1)
    url = f"https://{host}{url_path}"

    # Identifiant : job-id-{id} dans la classe CSS.
    id_match = re.search(r'job-id-(\d+)', tile_html)
    if not id_match:
        # Fallback : extraire l'ID de l'URL (dernier segment numérique).
        id_match = re.search(r'/(\d+)/?$', url_path)
        if not id_match:
            return None
    external_id = id_match.group(1)

    # Titre.
    title_match = re.search(r'jobTitle-link[^>]*>\s*([^<]+?)\s*</a>', tile_html)
    title = title_match.group(1).strip() if title_match else ""

    # Date : « Dec 20, 2026 ».
    date_match = re.search(r'section-date-value"[^>]*>\s*([^<]+?)\s*</div>', tile_html)
    posted_at = _parse_date(date_match.group(1).strip()) if date_match else None

    # Location : « Bogota, CO » ou « GIF-SUR-YVETTE, FR, 91190 ».
    loc_match = re.search(
        r'desktop-section-location.*?section-value[^>]*>\s*([^<]+?)\s*</div>',
        tile_html,
        re.DOTALL,
    )
    if not loc_match:
        # Fallback : chercher dans un format plus simple.
        loc_match = re.search(
            r'desktop-section-location[^>]*>.*?<div[^>]*>\s*([^<]+?)\s*</div>',
            tile_html,
            re.DOTALL,
        )
    locations = [loc_match.group(1).strip()] if loc_match else []

    if not title:
        return None

    return Job(
        company=company_name,
        ats="successfactors",
        external_id=external_id,
        title=title,
        locations=locations,
        url=url,
        department=None,
        remote=None,
        posted_at=posted_at,
    )


def _parse_table_layout(html: str, host: str, company_name: str) -> tuple[list[Job], int | None]:
    """Parse le layout « tableau » (Chiesi, LEO Pharma)."""
    # Extraire le <table id="searchresults">.
    table_match = re.search(r'<table id="searchresults".*?</table>', html, re.DOTALL)
    if not table_match:
        return [], None
    table_html = table_match.group(0)

    rows = re.findall(r'<tr class="data-row".*?</tr>', table_html, re.DOTALL)
    jobs = []
    for row in rows:
        job = _parse_table_row(row, host, company_name)
        if job:
            jobs.append(job)

    # Pas de aria-rowcount dans le layout tableau : on retourne None pour total.
    return jobs, None


def _parse_table_row(row_html: str, host: str, company_name: str) -> Job | None:
    """Extrait un Job d'une ligne de tableau (layout tableau)."""
    # URL et titre dans le lien jobTitle-link.
    link_match = re.search(r'jobTitle-link" href="([^"]+)"[^>]*>([^<]+)</a>', row_html)
    if not link_match:
        # Format alternatif : href avant class.
        link_match = re.search(
            r'href="([^"]+)"[^>]*class="jobTitle-link"[^>]*>([^<]+)</a>',
            row_html,
        )
    if not link_match:
        return None

    url_path = link_match.group(1)
    url = f"https://{host}{url_path}" if url_path.startswith("/") else url_path
    title = link_match.group(2).strip()

    # Identifiant : dernier segment numérique de l'URL.
    id_match = re.search(r'/(\d+)/?$', url_path)
    external_id = id_match.group(1) if id_match else url_path

    # Location : <span class="jobLocation">...
    loc_match = re.search(r'class="jobLocation"[^>]*>\s*([^<]+?)\s*</span>', row_html)
    locations = [loc_match.group(1).strip()] if loc_match else []

    # Date : <span class="jobDate">...
    date_match = re.search(r'class="jobDate"[^>]*>\s*([^<]+?)\s*</span>', row_html)
    posted_at = _parse_date(date_match.group(1).strip()) if date_match else None

    if not title:
        return None

    return Job(
        company=company_name,
        ats="successfactors",
        external_id=external_id,
        title=title,
        locations=locations,
        url=url,
        department=None,
        remote=None,
        posted_at=posted_at,
    )


# --- Utilitaires ---


def _parse_date(value: str) -> datetime | None:
    """Parse une date au format « Dec 20, 2026 » en datetime UTC."""
    if not value:
        return None
    for fmt in ("%b %d, %Y", "%d %b %Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt.replace(tzinfo=UTC)
        except ValueError:
            continue
    return None
