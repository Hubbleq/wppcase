"""Escrita dos artefatos em output/."""
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def save_raw(data: Any, report_type: str, output_dir: Path) -> Path:
    """JSON bruto em output/raw (fora do git) para reprocessar sem chamar a API."""
    path = output_dir / "raw" / f"{report_type}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def save_csv(df: pd.DataFrame, name: str, output_dir: Path) -> Path:
    path = output_dir / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    logger.info("%s: %d linhas em %s", name, len(df), path)
    return path


def save_process_id(process_id: str, start: str, end: str, output_dir: Path) -> Path:
    path = output_dir / "process_id.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"process_id={process_id}\nperiod={start}..{end}\n", encoding="utf-8")
    return path
