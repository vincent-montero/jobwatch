"""Point d'entrée en ligne de commande de jobwatch.

Commandes :
- list-companies : liste les entreprises configurées dans companies.yaml ;
- fetch          : collecte les offres de toutes les entreprises actives.
"""

import argparse

from jobwatch.config import Company, load_companies
from jobwatch.connectors import FETCHERS
from jobwatch.http_client import HttpClient


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="jobwatch", description="Veille centralisée des offres d'emploi."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-companies", help="Liste les entreprises configurées.")

    fetch_parser = subparsers.add_parser(
        "fetch", help="Collecte les offres des entreprises actives."
    )
    fetch_parser.add_argument(
        "--company", help="Ne collecter que cette entreprise (nom ou token)."
    )

    args = parser.parse_args()

    if args.command == "list-companies":
        _list_companies()
    elif args.command == "fetch":
        _fetch(company_filter=args.company)


def _list_companies() -> None:
    for company in load_companies():
        status = "active" if company.active else "inactive"
        print(f"{company.name} ({company.ats}, token={company.token}) [{status}]")


def _fetch(company_filter: str | None = None) -> None:
    companies = [c for c in load_companies() if c.active]
    if company_filter:
        companies = [
            c
            for c in companies
            if company_filter.lower() in (c.name.lower(), c.token.lower())
        ]
    with HttpClient() as client:
        for company in companies:
            _fetch_company(company, client)


def _fetch_company(company: Company, client: HttpClient) -> None:
    """Collecte une entreprise ; une erreur n'interrompt pas les autres."""
    fetch = FETCHERS[company.ats]
    try:
        jobs = fetch(company, client)
    except Exception as error:  # large volontairement : on veut continuer les autres
        print(f"\n## {company.name} — ERREUR : {error}")
        return
    print(f"\n## {company.name} — {len(jobs)} offres")
    for job in jobs:
        locations = ", ".join(job.locations)
        print(f"- {job.title} | {locations} | {job.url}")


if __name__ == "__main__":
    main()
