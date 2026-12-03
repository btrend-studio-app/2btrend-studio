"""Config loader. Everything resolves paths relative to the project root."""

import os
from functools import lru_cache

import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@lru_cache(maxsize=1)
def load_config(path=None):
    path = path or os.path.join(PROJECT_ROOT, "config.yaml")
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_root"] = PROJECT_ROOT
    return cfg


def resolve(cfg, rel_path):
    """Resolve a config path against the project root."""
    if os.path.isabs(rel_path):
        return rel_path
    return os.path.join(cfg["_root"], rel_path)
