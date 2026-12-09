"""Configuração lida do .env. Segredos ficam fora do repr para não vazar em logs."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_API_URL = "https://us-central1-hitchhikers-magrathea.cloudfunctions.net/technical_test"


@dataclass(frozen=True)
class Settings:
    api_url: str
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    jwt_key: str = field(repr=False)
    report_days: int = 60
    output_dir: Path = ROOT / "output"
    timeout: float = 30.0
    max_retries: int = 5
    backoff_base: float = 1.0
    poll_interval: float = 5.0
    poll_timeout: float = 600.0


class ConfigError(RuntimeError):
    """Credencial obrigatória ausente no ambiente."""


def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(f"Variável {name} ausente. Gere o .env com scripts/make_env.py")
    return value


def _report_days() -> int:
    raw = os.getenv("REPORT_DAYS", "60")
    if not raw.isdigit() or not 1 <= int(raw) <= 60:
        raise ConfigError(f"REPORT_DAYS deve ser um inteiro entre 1 e 60, veio {raw!r}")
    return int(raw)


def load_settings(env_file: Path | None = None) -> Settings:
    load_dotenv(env_file or ROOT / ".env")
    return Settings(
        api_url=os.getenv("API_URL", DEFAULT_API_URL),
        client_id=_require("CLIENT_ID"),
        client_secret=_require("CLIENT_SECRET"),
        jwt_key=_require("JWT_KEY"),
        report_days=_report_days(),
    )
