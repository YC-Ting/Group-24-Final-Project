"""Academic units from https://www.nthu.edu.tw/units/education and its English directory."""

import json
from pathlib import Path

from services.i18n import DEFAULT_LANGUAGE, current_language


DEPARTMENTS = json.loads(
    (Path(__file__).parent.parent / "data" / "nthu_departments.json").read_text(encoding="utf-8")
)


def search_label(name, *, language):
    english = DEPARTMENTS.get(name)
    if not english:
        return name
    if language == DEFAULT_LANGUAGE:
        return f"{name} · {english}"
    return f"{english} · {name}"


def department_name(name):
    if current_language() == DEFAULT_LANGUAGE:
        return name
    return DEPARTMENTS.get(name, name)
