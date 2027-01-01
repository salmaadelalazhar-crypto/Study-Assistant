"""Automatic Arabic/English language detection and translation lookup."""
from __future__ import annotations

import json
import locale
import os
import re
from functools import lru_cache
from pathlib import Path


def select_language(code: str | None) -> str:
    norm = (code or "").replace("_", "-").strip().lower()
    return "ar" if norm.split("-", maxsplit=1)[0] == "ar" else "en"


def device_locale() -> str:
    # Check Android Java Locale when running inside Briefcase/Chaquopy
    try:
        from java import jclass  # type: ignore

        loc = jclass("java.util.Locale").getDefault()
        lang = str(loc.getLanguage() or "")
        if lang:
            return lang
    except Exception:
        pass
    try:
        loc_val = locale.getlocale()[0]
        if loc_val:
            return str(loc_val)
    except Exception:
        pass
    return "en"


def language() -> str:
    override = os.environ.get("STUDY_ASSISTANT_LANG")
    if override:
        return select_language(override)
    return select_language(device_locale())


def is_arabic() -> bool:
    return language() == "ar"


@lru_cache(maxsize=1)
def _catalog() -> dict[str, str]:
    path = Path(__file__).with_name("translations.json")
    return json.loads(path.read_text(encoding="utf-8"))


def tr(arabic: str, **values) -> str:
    text = arabic if is_arabic() else _catalog().get(arabic, arabic)
    if not values:
        return text
    return re.sub(r"\{v\d+(?::[^{}]+)?\}", lambda m: m.group(0).format(**values), text)
