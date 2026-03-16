from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_config(config_path: str = "config/config.json") -> dict[str, Any]:
    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    if not path.is_file():
        raise FileNotFoundError(f"Configuration path is not a file: {config_path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)