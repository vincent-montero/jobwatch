"""Tests du client HTTP, sans réseau : httpx.MockTransport simule le serveur."""

import json
import time

import httpx
import pytest

from jobwatch.http_client import HttpClient


def make_client(handler, **kwargs) -> HttpClient:
    """Crée un HttpClient branché sur un faux serveur, avec des temporisations minuscules."""
    kwargs.setdefault("min_interval", 0.01)
    kwargs.setdefault("backoff_base", 0.01)
    return HttpClient(transport=httpx.MockTransport(handler), **kwargs)


def test_get_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    with make_client(handler) as client:
        response = client.get("https://example.com/jobs")

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_user_agent_identifiable() -> None:
    """Le User-Agent doit permettre au serveur de nous identifier."""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["ua"] = request.headers["user-agent"]
        return httpx.Response(200)

    with make_client(handler) as client:
        client.get("https://example.com/jobs")

    assert "jobwatch" in captured["ua"]


def test_rate_limiting_same_host() -> None:
    """Deux requêtes vers le même hôte sont espacées d'au moins min_interval."""
    calls: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(time.monotonic())
        return httpx.Response(200, json={})

    with make_client(handler, min_interval=0.05) as client:
        client.get("https://example.com/a")
        client.get("https://example.com/b")

    assert calls[1] - calls[0] >= 0.05


def test_retry_on_server_error() -> None:
    """Un 500 est suivi de retries ; le 3e appel réussit."""
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(500)
        return httpx.Response(200, json={"ok": True})

    with make_client(handler) as client:
        response = client.get("https://example.com/jobs")

    assert response.status_code == 200
    assert calls == 3


def test_no_retry_on_404() -> None:
    """Une erreur 4xx (hors 429) est définitive : pas de retry."""
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404)

    with make_client(handler) as client:
        with pytest.raises(httpx.HTTPStatusError):
            client.get("https://example.com/jobs")

    assert calls == 1


def test_post_sends_json_body() -> None:
    """POST envoie bien le corps JSON (utilisé par le connecteur Workable)."""
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["body"] = request.read().decode()
        return httpx.Response(200, json={"ok": True})

    with make_client(handler) as client:
        response = client.post("https://example.com/jobs", json={"query": ""})

    assert response.status_code == 200
    assert captured["method"] == "POST"
    assert json.loads(captured["body"]) == {"query": ""}


def test_retry_exhaustion_raises() -> None:
    """Si l'erreur persiste après tous les retries, on lève une exception."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with make_client(handler, max_retries=2) as client:
        with pytest.raises(httpx.HTTPStatusError):
            client.get("https://example.com/jobs")
