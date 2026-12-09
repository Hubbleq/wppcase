"""Token OAuth com cache e renovação pelo expires_in retornado pela API."""
import logging
import time
from typing import Any, Callable

import requests

from src.api_client import ApiClient, ApiError, UnauthorizedError
from src.config import Settings

logger = logging.getLogger(__name__)

# A doc fala em 1h, mas a API já devolveu 600 e 3600; vale o expires_in da resposta.
DEFAULT_EXPIRES_IN = 600
# renova antes do vencimento para o token não expirar no meio de uma chamada
RENEW_MARGIN_S = 30


class TokenManager:
    def __init__(
        self,
        client: ApiClient,
        settings: Settings,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.client = client
        self.settings = settings
        self.clock = clock
        self._token: str | None = None
        self._expires_at = 0.0

    def get_token(self) -> str:
        if self._token is None or self.clock() >= self._expires_at:
            return self._refresh()
        return self._token

    def invalidate(self) -> None:
        self._token = None

    def _refresh(self) -> str:
        try:
            body = self.client.post(self._credentials_payload()).json()
        except UnauthorizedError as exc:
            raise ApiError("Credenciais recusadas pela API (401)", 401) from exc
        if "access_token" not in body:
            raise ApiError("Resposta de autenticação sem access_token")
        expires_in = int(body.get("expires_in") or DEFAULT_EXPIRES_IN)
        self._token = body["access_token"]
        self._expires_at = self.clock() + max(expires_in - RENEW_MARGIN_S, 0)
        logger.info("Token obtido, válido por %ss", expires_in)
        return self._token

    def _credentials_payload(self) -> dict[str, Any]:
        return {
            "resource": "get_access_token",
            "credentials": {
                "grant_type": "client_credentials",
                "client_id": self.settings.client_id,
                "client_secret": self.settings.client_secret,
                "jwt_key": self.settings.jwt_key,
            },
        }


class AuthenticatedClient:
    """Injeta o token em cada chamada e renova uma vez se a API responder 401."""

    def __init__(self, client: ApiClient, tokens: TokenManager) -> None:
        self.client = client
        self.tokens = tokens

    def call(self, payload: dict[str, Any]) -> requests.Response:
        try:
            return self._send(payload)
        except UnauthorizedError:
            logger.warning("%s: 401, renovando token", payload.get("resource"))
            self.tokens.invalidate()
            return self._send(payload)

    def _send(self, payload: dict[str, Any]) -> requests.Response:
        token = self.tokens.get_token()
        return self.client.post({**payload, "access_token": token}, token=token)
