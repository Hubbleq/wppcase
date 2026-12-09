"""Fakes compartilhados. Nenhum teste toca a rede."""
from typing import Any

import pytest
import requests

from src.config import Settings


class FakeResponse:
    def __init__(self, status: int, body: Any = None, headers: dict | None = None) -> None:
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self.text = str(body)

    def json(self) -> Any:
        return self._body


class FakeSession:
    """Devolve respostas (ou levanta exceções) na ordem configurada e grava as chamadas."""

    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, json: dict, headers: dict, timeout: float) -> FakeResponse:
        self.calls.append({"json": json, "headers": headers})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def settings() -> Settings:
    return Settings(api_url="http://fake", client_id="id", client_secret="secret", jwt_key="jwt")


@pytest.fixture
def network_error() -> requests.ConnectionError:
    return requests.ConnectionError("boom")
