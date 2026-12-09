import pytest

from src.api_client import ApiClient, ApiError
from src.auth import AuthenticatedClient, TokenManager
from tests.conftest import FakeResponse, FakeSession


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def token_response(token: str, expires_in: int = 600) -> FakeResponse:
    return FakeResponse(200, {"access_token": token, "token_type": "Bearer",
                              "expires_in": expires_in})


def make_manager(responses: list, settings, clock: Clock) -> tuple[TokenManager, FakeSession]:
    session = FakeSession(responses)
    client = ApiClient("http://fake", max_retries=0, session=session, sleep=lambda _: None)
    return TokenManager(client, settings, clock=clock), session


def test_token_is_cached_until_expiry(settings) -> None:
    clock = Clock()
    manager, session = make_manager([token_response("t1"), token_response("t2")], settings, clock)
    assert manager.get_token() == "t1"
    clock.now = 500  # dentro de 600 - margem de 30
    assert manager.get_token() == "t1"
    clock.now = 571
    assert manager.get_token() == "t2"
    assert len(session.calls) == 2


def test_uses_expires_in_from_response(settings) -> None:
    clock = Clock()
    manager, _ = make_manager([token_response("t1", 60), token_response("t2")], settings, clock)
    manager.get_token()
    clock.now = 31
    assert manager.get_token() == "t2"


def test_null_expires_in_uses_default(settings) -> None:
    clock = Clock()
    response = FakeResponse(200, {"access_token": "t1", "expires_in": None})
    manager, _ = make_manager([response, token_response("t2")], settings, clock)
    assert manager.get_token() == "t1"
    clock.now = 571
    assert manager.get_token() == "t2"


def test_invalid_credentials_raise(settings) -> None:
    manager, _ = make_manager([FakeResponse(401, "Invalid client credentials")], settings, Clock())
    with pytest.raises(ApiError, match="Credenciais"):
        manager.get_token()


def test_settings_repr_hides_secrets(settings) -> None:
    assert "secret" not in repr(settings) and "jwt" not in repr(settings)


def test_authenticated_client_renews_token_on_401(settings) -> None:
    clock = Clock()
    manager, session = make_manager(
        [token_response("old"), FakeResponse(401, "expired"), token_response("new"),
         FakeResponse(200, {"ok": 1})],
        settings, clock,
    )
    api = AuthenticatedClient(manager.client, manager)
    assert api.call({"resource": "check_report"}).json() == {"ok": 1}
    assert session.calls[-1]["json"]["access_token"] == "new"
    assert session.calls[-1]["headers"]["Authorization"] == "Bearer new"
