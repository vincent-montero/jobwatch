"""Tests des filtres (mots-clés et localisation)."""

from jobwatch.filters import Filters, keyword_match, load_filters, location_match, select_jobs
from jobwatch.models import Job

# Jeu de filtres minimal pour les tests unitaires.
FILTERS = Filters(
    include=["data science", "data scientist", "clinical development", "ai"],
    exclude=["cro"],
    europe=["france", "paris", "emea", "eu", "london", "uk"],
    us=["united states", "usa", "u.s.", "us", "new york", "boston", "MA", "NY", "CA"],
)


def make_job(
    title: str = "Data Scientist",
    locations: list[str] | None = None,
    remote: bool | None = None,
    department: str | None = None,
) -> Job:
    return Job(
        company="Acme",
        ats="greenhouse",
        external_id="1",
        title=title,
        locations=locations or [],
        url="https://example.com/1",
        department=department,
        remote=remote,
    )


# --- Mots-clés ---


def test_include_keyword_in_title() -> None:
    assert keyword_match(make_job(title="Senior Data Scientist"), FILTERS)


def test_include_keyword_case_insensitive() -> None:
    assert keyword_match(make_job(title="DATA SCIENCE manager"), FILTERS)


def test_whole_word_semantics() -> None:
    """« data science » ne matche pas « data scientist » (mot entier) : d'où les deux entrées."""
    filters = Filters(include=["data science"], exclude=[], europe=[], us=[])
    assert not keyword_match(make_job(title="Data Scientist"), filters)
    assert keyword_match(make_job(title="Data Science Lead"), filters)


def test_short_keyword_needs_boundaries() -> None:
    """« ai » ne doit pas matcher « said » ni « detail » (frontières de mot)."""
    filters = Filters(include=["ai"], exclude=[], europe=[], us=[])
    assert keyword_match(make_job(title="AI Scientist"), filters)
    assert not keyword_match(make_job(title="He said no"), filters)
    assert not keyword_match(make_job(title="Detail-oriented"), filters)


def test_exclude_keyword_wins() -> None:
    assert not keyword_match(make_job(title="Data Scientist, CRO"), FILTERS)


def test_exclude_respects_boundaries() -> None:
    """« cro » ne doit pas exclure « Crown » ou « micro »."""
    assert keyword_match(make_job(title="Data Scientist, Crown Bio"), FILTERS)


def test_keyword_in_department() -> None:
    """Le department compte aussi : titre sans motif, department avec motif."""
    job = make_job(title="Manager", department="Clinical Development")
    assert keyword_match(job, FILTERS)


def test_no_keyword_anywhere() -> None:
    assert not keyword_match(make_job(title="Account Executive"), FILTERS)


# --- Localisation ---


def test_europe_location_kept() -> None:
    assert location_match(make_job(locations=["Paris"], remote=False), FILTERS)
    assert location_match(make_job(locations=["London, UK"]), FILTERS)
    assert location_match(make_job(locations=["Paris / Remote EU"]), FILTERS)


def test_us_only_excluded_even_if_remote() -> None:
    """Règle 2 avant règle 3 : « Remote - United States » est exclu."""
    assert not location_match(make_job(locations=["United States"], remote=True), FILTERS)
    assert not location_match(
        make_job(locations=["Remote-Friendly, United States"], remote=True), FILTERS
    )


def test_us_state_code_detected() -> None:
    """« Boston, MA » sans pays : le code d'État US est détecté."""
    assert not location_match(make_job(locations=["Boston, MA"], remote=True), FILTERS)
    assert not location_match(make_job(locations=["New York City, NY"]), FILTERS)
    assert not location_match(make_job(locations=["San Francisco, CA"]), FILTERS)


def test_europe_wins_over_us() -> None:
    """Règle 1 avant règle 2 : une offre multi-lieux avec l'Europe est retenue."""
    job = make_job(locations=["Paris", "New York"], remote=False)
    assert location_match(job, FILTERS)


def test_remote_without_location_info_kept() -> None:
    """Règle 3 : remote sans aucun indice de lieu."""
    assert location_match(make_job(locations=[], remote=True), FILTERS)


def test_no_info_not_remote_excluded() -> None:
    """Règle 4 : ni Europe, ni US, ni remote -> exclu."""
    assert not location_match(make_job(locations=["Singapore"], remote=None), FILTERS)
    assert not location_match(make_job(locations=[], remote=None), FILTERS)
    assert not location_match(make_job(locations=["Tokyo, Japan"], remote=False), FILTERS)


def test_us_pattern_boundaries() -> None:
    """« us » ne matche pas à l'intérieur d'un mot (ex. « Status »)."""
    filters = Filters(include=[], exclude=[], europe=[], us=["us"])
    assert not location_match(make_job(locations=["Status Quo"], remote=None), filters)


# --- Combinaison et chargement ---


def test_select_jobs_combines_both_filters() -> None:
    jobs = [
        make_job(title="Data Scientist", locations=["Paris"]),  # retenu
        make_job(title="Data Scientist", locations=["Boston, MA"]),  # exclu (US)
        make_job(title="Account Executive", locations=["Paris"]),  # exclu (mot-clé)
        make_job(title="AI Scientist", locations=[], remote=True),  # retenu
    ]
    selected = select_jobs(jobs, FILTERS)
    assert [j.title for j in selected] == ["Data Scientist", "AI Scientist"]


def test_load_real_filters_file() -> None:
    """Le vrai filters.yaml se charge et contient des règles non vides."""
    filters = load_filters()
    assert filters.include and filters.exclude
    assert filters.europe and filters.us
    # Vérification rapide sur des cas réels de la base.
    assert keyword_match(make_job(title="Machine Learning Engineer"), filters)
    assert location_match(make_job(locations=["Paris"]), filters)
    assert not location_match(make_job(locations=["San Francisco, CA"]), filters)
