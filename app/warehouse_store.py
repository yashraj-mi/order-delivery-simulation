"""Warehouses are saved per network, so changing the network keeps them apart."""
import json
from pathlib import Path

from config.settings import WAREHOUSE_DIR


def path_for(net_file):
    """config/warehouses/<network name>.json"""
    name = Path(net_file).name.removesuffix(".gz").removesuffix(".xml").removesuffix(".net")
    return WAREHOUSE_DIR / f"{name}.json"


def read(net_file):
    """Saved warehouse entries for this network; empty if none yet."""
    path = path_for(net_file)
    if not path.is_file():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON: {error}") from error


def save(net_file, entries):
    path = path_for(net_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    return path
