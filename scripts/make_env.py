"""Gera o .env a partir do credenciais.json sem exibir os valores.

Uso: python scripts/make_env.py [caminho/credenciais.json]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ("client_id", "client_secret", "jwt_key")


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "credenciais.json"
    creds = json.loads(source.read_text(encoding="utf-8"))
    missing = [k for k in KEYS if not creds.get(k)]
    if missing:
        raise SystemExit(f"Chaves ausentes no credenciais.json: {missing}")
    lines = [f"API_URL={creds['url']}"] if creds.get("url") else []
    lines += [f"{k.upper()}={creds[k]}" for k in KEYS]
    (ROOT / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(".env gerado com CLIENT_ID, CLIENT_SECRET e JWT_KEY (valores ocultos)")


if __name__ == "__main__":
    main()
