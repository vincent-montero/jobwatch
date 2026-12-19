"""Premier test de fumée : vérifie que la chaîne éditable + pytest fonctionne."""

from jobwatch.cli import build_greeting


def test_build_greeting() -> None:
    assert build_greeting("Vincent") == "Bonjour Vincent !"
