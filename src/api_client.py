"""Cliente HTTP da API com retry e backoff exponencial."""
import logging
import time
from typing import Any, Callable

import requests

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER_S = 60.0
NETWORK_ERRORS = (requests.ConnectionError, requests.Timeout)


class ApiError(RuntimeError):
    """Erro não recuperável da API (400, 404 ou retries esgotados)."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class UnauthorizedError(ApiError):
    """401: quem chama decide renovar o token e tentar de novo."""


class ApiClient:
    def __init__(
        self,
        url: str,
        timeout: float = 30.0,
        max_retries: int = 5,
        backoff_base: float = 1.0,
        session: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.session = session or requests.Session()
        self.sleep = sleep

    def post(self, payload: dict[str, Any], token: str | None = None) -> requests.Response:
        """POST com retry. Devolve a resposta em 200/202 e levanta ApiError no resto."""
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        resource = payload.get("resource")
        attempt = 0
        while True:
            try:
                response = self.session.post(
                    self.url, json=payload, headers=headers, timeout=self.timeout
                )
            except NETWORK_ERRORS as exc:
                # erro de rede: espera e tenta de novo
                self._wait_or_raise(attempt, resource, f"erro de rede: {type(exc).__name__}")
            else:
                # status final: devolve ou levanta erro sem retry
                if response.status_code not in RETRYABLE_STATUS:
                    return self._check(response, resource)
                self._wait_or_raise(attempt, resource, f"HTTP {response.status_code}", response)
            attempt += 1

    def _check(self, response: requests.Response, resource: Any) -> requests.Response:
        status = response.status_code
        if status in (200, 202):
            return response
        if status == 401:
            raise UnauthorizedError(f"{resource}: não autorizado", status)
        raise ApiError(f"{resource}: HTTP {status} - {response.text[:200]}", status)

    def _wait_or_raise(
        self, attempt: int, resource: Any, reason: str, response: requests.Response | None = None
    ) -> None:
        if attempt >= self.max_retries:
            status = response.status_code if response is not None else None
            raise ApiError(f"{resource}: {reason} após {attempt + 1} tentativas", status)
        delay = self._delay(attempt, response)
        logger.warning("%s: %s, nova tentativa em %.1fs", resource, reason, delay)
        self.sleep(delay)

    def _delay(self, attempt: int, response: requests.Response | None) -> float:
        # Retry-After do 429 tem prioridade sobre o backoff calculado.
        retry_after = response.headers.get("Retry-After") if response is not None else None
        if retry_after and retry_after.isdigit():
            return min(float(retry_after), MAX_RETRY_AFTER_S)
        return self.backoff_base * 2**attempt
