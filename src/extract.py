"""Geração, polling e download dos relatórios."""
import logging
import time
from datetime import date, timedelta
from typing import Any, Callable

from src.api_client import ApiError
from src.auth import AuthenticatedClient

logger = logging.getLogger(__name__)

REPORT_TYPES = ("transactions", "products", "media_performance")


class ReportTimeoutError(ApiError):
    """O relatório não ficou pronto dentro do tempo limite."""


def report_period(today: date, days: int = 60) -> tuple[str, str]:
    """Período de `days` dias corridos terminando hoje (inclusive)."""
    if not 1 <= days <= 60:
        raise ValueError("A API só aceita até 60 dias")
    start = today - timedelta(days=days - 1)
    return start.isoformat(), today.isoformat()


def generate_report(api: AuthenticatedClient, start: str, end: str) -> str:
    payload = {"resource": "generate_report", "period": {"start": start, "end": end}}
    body = api.call(payload).json()
    process_id = body.get("process_id")
    if not process_id:
        raise ApiError(f"generate_report sem process_id: {body}")
    logger.info("Relatório solicitado (%s a %s), process_id=%s", start, end, process_id)
    return process_id


class Poller:
    """Repete uma checagem até ela ficar pronta ou estourar o tempo limite."""

    def __init__(
        self,
        interval: float,
        timeout: float,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.interval = interval
        self.timeout = timeout
        self.sleep = sleep
        self.clock = clock

    def until(self, check: Callable[[], Any | None], what: str) -> Any:
        deadline = self.clock() + self.timeout
        while True:
            result = check()
            if result is not None:
                return result
            if self.clock() >= deadline:
                raise ReportTimeoutError(f"{what}: não ficou pronto em {self.timeout:.0f}s")
            logger.info("%s: ainda processando, aguardando %.0fs", what, self.interval)
            self.sleep(self.interval)


def wait_until_ready(api: AuthenticatedClient, process_id: str, poller: Poller) -> None:
    def check() -> bool | None:
        body = api.call({"resource": "check_report", "process_id": process_id}).json()
        return True if body.get("ready") is True else None

    poller.until(check, "check_report")
    logger.info("Relatório %s pronto", process_id)


def get_data(api: AuthenticatedClient, process_id: str, report_type: str, poller: Poller) -> Any:
    """Baixa um relatório. O 202 ("report not ready") volta para o polling."""
    payload = {"resource": "get_data", "report_type": report_type, "process_id": process_id}

    def check() -> Any | None:
        response = api.call(payload)
        return None if response.status_code == 202 else response.json()

    data = poller.until(check, f"get_data[{report_type}]")
    logger.info("get_data[%s]: %d registros", report_type, len(data))
    return data


def extract_all(api: AuthenticatedClient, process_id: str, poller: Poller) -> dict[str, Any]:
    wait_until_ready(api, process_id, poller)
    return {rtype: get_data(api, process_id, rtype, poller) for rtype in REPORT_TYPES}
