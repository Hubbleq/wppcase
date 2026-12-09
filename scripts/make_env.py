"""Gera o .env a partir do credenciais.json sem exibir nenhum valor.

Uso: python scripts/make_env.py [caminho/credenciais.json]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_URL = "https://us-central1-hitchhikers-magrathea.cloudfunctions.net/technical_test"
REQUIRED = ("CLIENT_ID", "CLIENT_SECRET", "JWT_KEY")


def normalize_key(key: str) -> str:
    """clientId, ClientId e client_id viram CLIENT_ID."""
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key)
    return re.sub(r"[^A-Za-z0-9]+", "_", snake).strip("_").upper()


def flatten(data: dict) -> dict[str, str]:
    """Achata um nível de aninhamento (ex.: {"credentials": {...}})."""
    flat: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            flat.update(flatten(value))
        else:
            flat[normalize_key(key)] = str(value)
    return flat


def build_env(creds: dict[str, str]) -> str:
    missing = [k for k in REQUIRED if not creds.get(k)]
    if missing:
        raise SystemExit(f"Chaves ausentes no credenciais.json: {missing}")
    lines = [f"API_URL={API_URL}"]
    lines += [f"{k}={creds[k]}" for k in REQUIRED]
    lines.append("REPORT_DAYS=60")
    return "\n".join(lines) + "\n"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "credenciais.json"
    creds = flatten(json.loads(source.read_text(encoding="utf-8")))
    (ROOT / ".env").write_text(build_env(creds), encoding="utf-8")
    print(f".env gerado com as chaves: {', '.join(REQUIRED)} (valores ocultos)")


if __name__ == "__main__":
    main()
