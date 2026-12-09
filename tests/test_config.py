import pytest

from src.config import ConfigError, load_settings


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path) -> pytest.MonkeyPatch:
    for key in ("CLIENT_ID", "CLIENT_SECRET", "JWT_KEY"):
        monkeypatch.setenv(key, "x")
    monkeypatch.chdir(tmp_path)
    return monkeypatch


@pytest.mark.parametrize("value", ["90", "0", "abc"])
def test_invalid_report_days_is_config_error(env, tmp_path, value: str) -> None:
    env.setenv("REPORT_DAYS", value)
    with pytest.raises(ConfigError, match="REPORT_DAYS"):
        load_settings(tmp_path / "vazio.env")


def test_missing_credential_is_config_error(env, tmp_path) -> None:
    env.delenv("JWT_KEY")
    with pytest.raises(ConfigError, match="JWT_KEY"):
        load_settings(tmp_path / "vazio.env")
