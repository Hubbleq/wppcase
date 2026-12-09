"""Pipeline completo: autentica, gera o relatório, baixa, transforma e exporta.

Uso: python -m src.main [--process-id ID]
"""
import argparse
import logging
import sys
from datetime import date

from src.api_client import ApiClient, ApiError
from src.auth import AuthenticatedClient, TokenManager
from src.config import ConfigError, Settings, load_settings
from src.export import save_csv, save_process_id, save_raw
from src.extract import Poller, extract_all, generate_report, report_period
from src.transform import join_transactions_products, media_performance_to_df

logger = logging.getLogger("pipeline")


def build_api(settings: Settings) -> AuthenticatedClient:
    client = ApiClient(settings.api_url, settings.timeout, settings.max_retries,
                       settings.backoff_base)
    return AuthenticatedClient(client, TokenManager(client, settings))


def run(settings: Settings, process_id: str | None = None) -> str:
    api = build_api(settings)
    if process_id is None:
        start, end = report_period(date.today(), settings.report_days)
        process_id = generate_report(api, start, end)
        save_process_id(process_id, start, end, settings.output_dir)

    reports = extract_all(api, process_id, Poller(settings.poll_interval, settings.poll_timeout))
    for report_type, data in reports.items():
        save_raw(data, report_type, settings.output_dir)

    final = join_transactions_products(reports["transactions"], reports["products"])
    save_csv(final, "transactions_products", settings.output_dir)
    save_csv(media_performance_to_df(reports["media_performance"]), "media_performance",
             settings.output_dir)
    return process_id


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--process-id", help="Reaproveita um relatório já gerado")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = parse_args()
    try:
        process_id = run(load_settings(), args.process_id)
    # ValueError cobre JSON inválido e o MergeError do pandas
    except (ConfigError, ApiError, ValueError) as exc:
        logger.error("Falha no pipeline: %s", exc)
        return 1
    logger.info("Concluído. process_id=%s", process_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
