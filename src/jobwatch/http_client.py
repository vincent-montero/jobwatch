"""Client HTTP partagé pour tous les connecteurs.

Applique les règles réseau du projet :
- User-Agent identifiable (on assume nos requêtes) ;
- timeout sur chaque requête ;
- retries avec backoff exponentiel sur les erreurs transitoires (429, 5xx, réseau) ;
- au maximum 1 requête par seconde et par hôte.
"""

import time
from typing import Any

import httpx

USER_AGENT = "jobwatch/0.1 (veille perso offres emploi ; contact: vincent_montero@icloud.com)"
DEFAULT_TIMEOUT = 30.0  # secondes


class HttpClient:
    """Petit client HTTP avec retries et rate limiting par hôte."""

    def __init__(
        self,
        min_interval: float = 1.0,
        max_retries: int = 3,
        backoff_base: float = 1.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=DEFAULT_TIMEOUT,
            follow_redirects=True,
            transport=transport,  # None en production ; MockTransport dans les tests
        )
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        # Horodatage de la dernière requête par hôte, pour le rate limiting.
        self._last_request_at: dict[str, float] = {}

    def get(self, url: str) -> httpx.Response:
        """GET avec retries (voir _request)."""
        return self._request("GET", url)

    def post(self, url: str, json: dict | None = None) -> httpx.Response:
        """POST avec corps JSON et retries (voir _request)."""
        return self._request("POST", url, json=json)

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Requête avec retries.

        Lève httpx.HTTPStatusError si l'erreur persiste après les retries,
        ou immédiatement pour les erreurs 4xx définitives (404, 403...).
        """
        host = httpx.URL(url).host or ""
        for attempt in range(self._max_retries + 1):
            self._throttle(host)
            try:
                response = self._client.request(method, url, **kwargs)
            except httpx.TransportError:
                # Erreur réseau (DNS, timeout, connexion refusée) : transitoire.
                if attempt < self._max_retries:
                    self._backoff(attempt)
                    continue
                raise
            if response.status_code == 429 or response.status_code >= 500:
                # 429 (too many requests) et 5xx (erreur serveur) : transitoire.
                if attempt < self._max_retries:
                    self._backoff(attempt, response)
                    continue
            # Autres 4xx : erreur définitive, inutile de réessayer.
            response.raise_for_status()
            return response
        raise RuntimeError("inattendu : sortie de boucle de retries sans retour")

    def _throttle(self, host: str) -> None:
        """Espace les requêtes vers un même hôte d'au moins min_interval secondes."""
        last = self._last_request_at.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < self._min_interval:
                time.sleep(self._min_interval - elapsed)
        self._last_request_at[host] = time.monotonic()

    def _backoff(self, attempt: int, response: httpx.Response | None = None) -> None:
        """Attend avant de réessayer.

        Si le serveur fournit un en-tête Retry-After (en secondes), on le suit ;
        sinon backoff exponentiel : backoff_base * 2^attempt (1s, 2s, 4s...).
        """
        if response is not None:
            retry_after = response.headers.get("Retry-After")
            if retry_after is not None and retry_after.isdigit():
                time.sleep(int(retry_after))
                return
        time.sleep(self._backoff_base * 2**attempt)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "HttpClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


# --- Client alternatif basé sur curl_cffi (pour les hôtes derrière WAF) ---


class CurlCffiResponse:
    """Adaptateur qui expose une interface similaire à httpx.Response.

    Permet aux connecteurs d'utiliser indifféremment HttpClient ou
    CurlCffiClient sans changer leur code.
    """

    def __init__(self, raw: Any) -> None:
        self._raw = raw
        self.status_code = raw.status_code
        self.headers = dict(raw.headers)
        self.text = raw.text

    def json(self) -> Any:
        return self._raw.json()

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            from httpx import HTTPStatusError, Request, Response

            request = Request("POST", "https://example.com")
            response = Response(self.status_code, request=request)
            raise HTTPStatusError(
                f"Client error '{self.status_code}' for url",
                request=request,
                response=response,
            )


class CurlCffiClient:
    """Client HTTP basé sur curl_cffi (libcurl) pour les hôtes derrière WAF.

    Cloudflare (Workday) bloque le fingerprint TLS de Python/httpx mais pas
    celui de libcurl. Ce client utilise curl_cffi avec impersonate="chrome"
    pour présenter un fingerprint TLS identique à un navigateur.

    Interface identique à HttpClient : get(), post(), context manager.
    Découvert le 2026-12-20 après recherche de solutions utilisées par
    d'autres projets open-source (job-hunting-copilot, Job_Application_Bot).
    """

    def __init__(
        self,
        min_interval: float = 1.0,
        max_retries: int = 3,
        backoff_base: float = 1.0,
        impersonate: str = "chrome",
    ) -> None:
        from curl_cffi import requests as curl_requests

        self._curl = curl_requests
        self._impersonate = impersonate
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        self._last_request_at: dict[str, float] = {}
        self._session = curl_requests.Session(impersonate=impersonate)

    def get(self, url: str) -> CurlCffiResponse:
        """GET avec retries (voir _request)."""
        return self._request("GET", url)

    def post(self, url: str, json: dict | None = None) -> CurlCffiResponse:
        """POST avec corps JSON et retries (voir _request)."""
        return self._request("POST", url, json=json)

    def _request(self, method: str, url: str, **kwargs: Any) -> CurlCffiResponse:
        """Requête avec retries, identique à HttpClient._request."""
        from urllib.parse import urlparse

        host = urlparse(url).netloc or ""
        for attempt in range(self._max_retries + 1):
            self._throttle(host)
            try:
                raw = self._session.request(
                    method,
                    url,
                    timeout=DEFAULT_TIMEOUT,
                    allow_redirects=True,
                    headers={"User-Agent": USER_AGENT},
                    **kwargs,
                )
            except Exception:
                # Erreur réseau : transitoire.
                if attempt < self._max_retries:
                    self._backoff(attempt)
                    continue
                raise
            response = CurlCffiResponse(raw)
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < self._max_retries:
                    self._backoff(attempt, response)
                    continue
            response.raise_for_status()
            return response
        raise RuntimeError("inattendu : sortie de boucle de retries sans retour")

    def _throttle(self, host: str) -> None:
        """Espace les requêtes vers un même hôte d'au moins min_interval secondes."""
        last = self._last_request_at.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < self._min_interval:
                time.sleep(self._min_interval - elapsed)
        self._last_request_at[host] = time.monotonic()

    def _backoff(self, attempt: int, response: CurlCffiResponse | None = None) -> None:
        """Attend avant de réessayer (même logique que HttpClient)."""
        if response is not None:
            retry_after = response.headers.get("Retry-After")
            if retry_after is not None and retry_after.isdigit():
                time.sleep(int(retry_after))
                return
        time.sleep(self._backoff_base * 2**attempt)

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> "CurlCffiClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
