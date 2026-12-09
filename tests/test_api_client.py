import pytest
import requests

from src.api_client import ApiClient, ApiError, UnauthorizedError
from tests.conftest import FakeResponse, FakeSession


def make_client(responses: list, sleeps: list[float]) -> tuple[ApiClient, FakeSession]:
    session = FakeSession(responses)
    client = ApiClient("http://fake", max_retries=3, backoff_base=1.0,
                       session=session, sleep=sleeps.append)
    return client, session


@pytest.mark.parametrize("status", [500, 503, 429])
def test_retries_on_retryable_status_with_backoff(status: int) -> None:
    sleeps: list[float] = []
    client, session = make_client([FakeResponse(status), FakeResponse(status),
                                   FakeResponse(200, {"ok": 1})], sleeps)
    assert client.post({"resource": "x"}).json() == {"ok": 1}
    assert sleeps == [1.0, 2.0]
    assert len(session.calls) == 3


def test_retries_on_network_error() -> None:
    sleeps: list[float] = []
    client, _ = make_client([requests.ConnectionError("boom"), FakeResponse(200, {})], sleeps)
    assert client.post({"resource": "x"}).status_code == 200
    assert sleeps == [1.0]


def test_respects_retry_after() -> None:
    sleeps: list[float] = []
    client, _ = make_client([FakeResponse(429, headers={"Retry-After": "7"}),
                             FakeResponse(200, {})], sleeps)
    client.post({"resource": "x"})
    assert sleeps == [7.0]


def test_retry_after_is_capped() -> None:
    sleeps: list[float] = []
    client, _ = make_client([FakeResponse(429, headers={"Retry-After": "3600"}),
                             FakeResponse(200, {})], sleeps)
    client.post({"resource": "x"})
    assert sleeps == [60.0]


def test_gives_up_after_max_retries() -> None:
    sleeps: list[float] = []
    client, session = make_client([FakeResponse(500)] * 4, sleeps)
    with pytest.raises(ApiError) as exc:
        client.post({"resource": "x"})
    assert exc.value.status == 500
    assert len(session.calls) == 4


@pytest.mark.parametrize("status", [400, 404])
def test_fails_fast_on_client_errors(status: int) -> None:
    sleeps: list[float] = []
    client, session = make_client([FakeResponse(status, "bad")], sleeps)
    with pytest.raises(ApiError) as exc:
        client.post({"resource": "x"})
    assert exc.value.status == status
    assert sleeps == [] and len(session.calls) == 1


def test_401_raises_unauthorized() -> None:
    client, _ = make_client([FakeResponse(401, "no")], [])
    with pytest.raises(UnauthorizedError):
        client.post({"resource": "x"})


def test_202_is_returned_to_caller() -> None:
    client, _ = make_client([FakeResponse(202, "report not ready")], [])
    assert client.post({"resource": "x"}).status_code == 202


def test_sends_bearer_header() -> None:
    client, session = make_client([FakeResponse(200, {})], [])
    client.post({"resource": "x"}, token="abc")
    assert session.calls[0]["headers"] == {"Authorization": "Bearer abc"}
