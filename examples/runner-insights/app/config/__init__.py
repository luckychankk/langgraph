from __future__ import annotations

from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parent / "defaults.yaml"
CONFIG = yaml.safe_load(CONFIG_PATH.read_text())

__all__ = ["CONFIG", "CONFIG_PATH"]
