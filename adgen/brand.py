"""Brand library: one saved place for the agency's identity.

Stored in assets/brand/brand.json (created with defaults on first
run) plus the logo file itself. The web settings panel edits it;
the video pipeline and the design engine read it on every run, so
the team never re-uploads or re-picks anything.
"""

import json
import os

from .config import PROJECT_ROOT

BRAND_DIR = os.path.join(PROJECT_ROOT, "assets", "brand")
BRAND_PATH = os.path.join(BRAND_DIR, "brand.json")

DEFAULTS = {
    "name": "2BTREND",
    "logo_path": "assets/logo/logo.png",
    "colors": {"accent": "#FDD42C", "bg": "#0E1117"},
    "fonts": {
        "bold": "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
        "regular": "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    },
    "default_voice": "ar-EG-SalmaNeural",
    "default_aspect": "wide",
    "default_mood": "calm",
}


def get_brand():
    """Brand settings, creating the file with defaults if missing."""
    os.makedirs(BRAND_DIR, exist_ok=True)
    if not os.path.exists(BRAND_PATH):
        save_brand(DEFAULTS)
        return dict(DEFAULTS)
    try:
        with open(BRAND_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        data = {}
    merged = dict(DEFAULTS)
    merged.update({k: v for k, v in data.items() if v})
    merged["colors"] = {**DEFAULTS["colors"],
                        **data.get("colors", {})}
    merged["fonts"] = {**DEFAULTS["fonts"], **data.get("fonts", {})}
    return merged


def save_brand(data):
    os.makedirs(BRAND_DIR, exist_ok=True)
    with open(BRAND_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


def resolve_brand_path(brand, key):
    p = brand.get(key, "")
    return p if os.path.isabs(p) else os.path.join(PROJECT_ROOT, p)
