"""Point d'entrée en ligne de commande de jobwatch.

Commandes :
- list-companies : liste les entreprises configurées dans companies.yaml ;
- fetch          : collecte les offres des entreprises actives, les enregistre
                   en base et affiche le diff (nouvelles / disparues) ;
- export-csv     : exporte les offres de la base vers un fichier CSV ;
- report         : génère le rapport HTML (filtré selon filters.yaml) ;
- serve          : lance le serveur web local (interface de visualisation).
"""

import argparse

from jobwatch.config import Company, load_companies
from jobwatch.connectors import FETCHERS
from jobwatch.http_client import CurlCffiClient, HttpClient
from jobwatch.report import export_csv, generate_report
from jobwatch.storage import Storage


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
    fetch_parser.add_argument(
        "--min-interval",
        type=float,
        default=1.0,
        help="Intervalle minimum entre requêtes par hôte, en secondes "
        "(défaut : 1.0 ; augmenter pour les hôtes Workday derrière WAF, ex. 5.0).",
    )
    fetch_parser.add_argument(
        "--client",
        choices=["auto", "httpx", "curl-cffi"],
        default="auto",
        help="Client HTTP : auto (curl-cffi si Workday détecté, sinon httpx), "
        "httpx (défaut historique), curl-cffi (contourne le fingerprinting WAF).",
    )

    export_parser = subparsers.add_parser(
        "export-csv", help="Exporte les offres de la base vers un CSV."
    )
    export_parser.add_argument(
        "--output", default="jobs.csv", help="Fichier de sortie (défaut : jobs.csv)."
    )
    export_parser.add_argument(
        "--status",
        choices=["new", "open", "closed"],
        help="N'exporter que les offres avec ce status.",
    )

    report_parser = subparsers.add_parser(
        "report", help="Génère le rapport HTML (filtré selon filters.yaml)."
    )
    report_parser.add_argument(
        "--output", default="report.html", help="Fichier de sortie (défaut : report.html)."
    )
    report_parser.add_argument(
        "--all",
        action="store_true",
        help="Inclure toutes les offres de la base, sans appliquer les filtres.",
    )

    serve_parser = subparsers.add_parser(
        "serve", help="Lance le serveur web local (interface de visualisation)."
    )
    serve_parser.add_argument(
        "--port", type=int, default=8000, help="Port d'écoute (défaut : 8000)."
    )
    serve_parser.add_argument(
        "--reload",
        action="store_true",
        help="Recharge automatiquement le serveur à chaque modification du code.",
    )

    args = parser.parse_args()

    if args.command == "list-companies":
        _list_companies()
    elif args.command == "fetch":
        _fetch(
            company_filter=args.company,
            min_interval=args.min_interval,
            client_type=args.client,
        )
    elif args.command == "export-csv":
        _export_csv(output=args.output, status=args.status)
    elif args.command == "report":
        _report(output=args.output, include_all=args.all)
    elif args.command == "serve":
        _serve(port=args.port, reload=args.reload)


def _list_companies() -> None:
    for company in load_companies():
        status = "active" if company.active else "inactive"
        print(f"{company.name} ({company.ats}, token={company.token}) [{status}]")


def select_companies(companies: list[Company], company_filter: str | None) -> list[Company]:
    """Filtre les entreprises par nom ou token (correspondance de sous-chaîne)."""
    if not company_filter:
        return companies
    needle = company_filter.lower()
    return [
        c for c in companies if needle in c.name.lower() or needle in c.token.lower()
    ]


def _fetch(
    company_filter: str | None = None,
    min_interval: float = 1.0,
    client_type: str = "auto",
) -> None:
    companies = select_companies(
        [c for c in load_companies() if c.active], company_filter
    )
    if not companies:
        print(f"Aucune entreprise active ne correspond à '{company_filter}'.")
        return

    # Choix du client HTTP :
    # - "httpx"     : client historique (httpx)
    # - "curl-cffi" : client libcurl (contourne le fingerprinting TLS WAF)
    # - "auto"      : curl-cffi si une entreprise Workday est présente, sinon httpx
    if client_type == "auto":
        has_workday = any(c.ats == "workday" for c in companies)
        client_type = "curl-cffi" if has_workday else "httpx"

    client_class = CurlCffiClient if client_type == "curl-cffi" else HttpClient
    if client_type == "curl-cffi":
        print("Client HTTP : curl-cffi (fingerprint TLS navigateur)")

    with client_class(min_interval=min_interval) as client, Storage() as storage:
        run_id = storage.start_run()
        for company in companies:
            _fetch_company(company, client, storage, run_id)
        storage.finish_run(run_id)


def _fetch_company(
    company: Company,
    client: HttpClient | CurlCffiClient,
    storage: Storage,
    run_id: int,
) -> None:
    """Collecte une entreprise et enregistre le résultat.

    En cas d'erreur, on n'enregistre RIEN pour cette entreprise : on ne peut
    pas déclarer disparues des offres qu'on n'a pas pu vérifier.
    """
    fetch = FETCHERS.get(company.ats)
    if fetch is None:
        print(f"\n## {company.name} — ATS '{company.ats}' non implémenté (ignoré)")
        return
    try:
        jobs = fetch(company, client)
    except Exception as error:  # large volontairement : on veut continuer les autres
        print(f"\n## {company.name} — ERREUR : {error} (offres existantes conservées)")
        return
    diff = storage.save_company_jobs(run_id, company.name, jobs)
    print(
        f"\n## {company.name} — {len(jobs)} offres "
        f"(+{len(diff.new)} nouvelles, -{len(diff.closed)} disparues)"
    )
    for job in diff.new:
        print(f"  + {job.title} | {', '.join(job.locations)}")
    for job in diff.closed:
        print(f"  - {job.title} | {', '.join(job.locations)}")


def _export_csv(output: str, status: str | None) -> None:
    with Storage() as storage:
        jobs = storage.get_jobs(status=status)
    export_csv(jobs, output)
    print(f"{len(jobs)} offres exportées vers {output}")


def _report(output: str, include_all: bool) -> None:
    path = generate_report(output, include_all=include_all)
    print(f"Rapport généré : {path}")


def _serve(port: int, reload: bool) -> None:
    """Lance le serveur web local avec uvicorn."""
    import uvicorn

    print(f"\njobwatch — interface web sur http://localhost:{port}")
    print("Appuie sur Ctrl+C pour arrêter.\n")
    uvicorn.run(
        "jobwatch.server:app",
        host="127.0.0.1",
        port=port,
        reload=reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
