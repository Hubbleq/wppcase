from datetime import date

import pytest

from src.extract import Poller, ReportTimeoutError, get_data, report_period, wait_until_ready
from tests.conftest import FakeResponse


class FakeApi:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = list(responses)
        self.payloads: list[dict] = []

    def call(self, payload: dict) -> FakeResponse:
        self.payloads.append(payload)
        return self.responses.pop(0)


def instant_poller(timeout: float = 100) -> Poller:
    clock = {"t": 0.0}

    def sleep(seconds: float) -> None:
        clock["t"] += seconds

    return Poller(interval=10, timeout=timeout, sleep=sleep, clock=lambda: clock["t"])


def test_report_period_ends_today_with_60_days() -> None:
    assert report_period(date(2026, 12, 8), 60) == ("2026-10-10", "2026-12-08")


def test_report_period_rejects_more_than_60_days() -> None:
    with pytest.raises(ValueError):
        report_period(date(2026, 12, 8), 61)


def test_wait_until_ready_polls_until_true() -> None:
    api = FakeApi([FakeResponse(200, {"ready": False}), FakeResponse(200, {"ready": True})])
    wait_until_ready(api, "pid", instant_poller())
    assert len(api.payloads) == 2


def test_wait_until_ready_times_out() -> None:
    api = FakeApi([FakeResponse(200, {"ready": False})] * 20)
    with pytest.raises(ReportTimeoutError):
        wait_until_ready(api, "pid", instant_poller(timeout=30))


def test_get_data_retries_on_202() -> None:
    api = FakeApi([FakeResponse(202, "report not ready"), FakeResponse(200, [{"a": 1}])])
    assert get_data(api, "pid", "products", instant_poller()) == [{"a": 1}]
    assert api.payloads[0]["report_type"] == "products"
