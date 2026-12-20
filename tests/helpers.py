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


def load_fixture_text(*parts: str) -> str:
    """Charge une fixture texte (HTML).

    Ex. load_fixture_text("successfactors", "servier_page1.html").
    """
    with open(FIXTURES_DIR.joinpath(*parts), encoding="utf-8") as f:
        return f.read()


class StubResponse:
    """Simule httpx.Response pour les tests de connecteurs (sans réseau)."""

    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def json(self) -> Any:
        return self._payload


class StubTextResponse:
    """Simule httpx.Response pour du contenu texte (HTML)."""

    def __init__(self, text: str) -> None:
        self.text = text

    def json(self) -> Any:
        raise NotImplementedError("StubTextResponse ne supporte pas .json()")


class StubClient:
    """Simule HttpClient : get/post renvoient une réponse construite depuis une fixture.

    Permet de tester les connecteurs sans aucun appel réseau, et de vérifier
    l'URL appelée via requested_urls.
    """

    def __init__(self, payload: Any) -> None:
        self._payload = payload
        self.requested_urls: list[str] = []
        self.requested_bodies: list[dict | None] = []

    def get(self, url: str) -> StubResponse:
        self.requested_urls.append(url)
        return StubResponse(self._payload)

    def post(self, url: str, json: dict | None = None) -> StubResponse:
        self.requested_urls.append(url)
        self.requested_bodies.append(json)
        return StubResponse(self._payload)


class StubTextClient:
    """Simule HttpClient pour du contenu texte (HTML) : get renvoie .text."""

    def __init__(self, text: str) -> None:
        self._text = text
        self.requested_urls: list[str] = []

    def get(self, url: str) -> StubTextResponse:
        self.requested_urls.append(url)
        return StubTextResponse(self._text)


class SequenceStubClient:
    """Simule HttpClient avec une SUITE de réponses (pour tester la pagination).

    Chaque appel dépile la réponse suivante ; quand la suite est épuisée,
    l'appel suivant échoue bruyamment (IndexError) plutôt que de boucler.
    """

    def __init__(self, payloads: list[Any]) -> None:
        self._payloads = list(payloads)
        self.requested_urls: list[str] = []
        self.requested_bodies: list[dict | None] = []

    def get(self, url: str) -> StubResponse:
        self.requested_urls.append(url)
        return StubResponse(self._payloads.pop(0))

    def post(self, url: str, json: dict | None = None) -> StubResponse:
        self.requested_urls.append(url)
        self.requested_bodies.append(json)
        return StubResponse(self._payloads.pop(0))


class SequenceStubTextClient:
    """Simule HttpClient avec une suite de réponses texte (HTML) pour la pagination."""

    def __init__(self, texts: list[str]) -> None:
        self._texts = list(texts)
        self.requested_urls: list[str] = []

    def get(self, url: str) -> StubTextResponse:
        self.requested_urls.append(url)
        return StubTextResponse(self._texts.pop(0))
