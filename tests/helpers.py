"""Helpers partagés par les tests (chargement de fixtures, client HTTP simulé).

Note : le mekanisme standard de pytest pour partager des fixtures est le
fichier conftest.py ; un simple module de helpers fait le travail ici.
"""

import json
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(*parts: str) -> Any:
    """Charge une fixture JSON, ex. load_fixture("greenhouse", "anthropic.json")."""
    with open(FIXTURES_DIR.joinpath(*parts), encoding="utf-8") as f:
        return json.load(f)


class StubResponse:
    """Simule httpx.Response pour les tests de connecteurs (sans réseau)."""

    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def json(self) -> Any:
        return self._payload


class StubClient:
    """Simule HttpClient : get() renvoie une réponse construite depuis une fixture.

    Permet de tester les connecteurs sans aucun appel réseau, et de vérifier
    l'URL appelée via requested_urls.
    """

    def __init__(self, payload: Any) -> None:
        self._payload = payload
        self.requested_urls: list[str] = []

    def get(self, url: str) -> StubResponse:
        self.requested_urls.append(url)
        return StubResponse(self._payload)
