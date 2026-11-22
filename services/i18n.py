"""Interface translations keyed by the Traditional Chinese message."""

import csv
from functools import lru_cache
from pathlib import Path

import streamlit as st


DEFAULT_LANGUAGE = "zh-TW"
LANGUAGES = {
    DEFAULT_LANGUAGE: "繁體中文",
    "en": "English",
    "my": "မြန်မာဘာသာ",
    "id": "Bahasa Indonesia",
}


@lru_cache(maxsize=1)
def _catalogs():
    catalogs = {code: {} for code in LANGUAGES}
    path = Path(__file__).parent.parent / "data" / "interface_messages.tsv"
    with path.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            for code in ("en", "my", "id"):
                catalogs[code][row[DEFAULT_LANGUAGE]] = row[code]
    return catalogs


def current_language():
    return st.session_state.get("interface_language", DEFAULT_LANGUAGE)


def messages():
    return _catalogs()[current_language()]


def tr(message, *args, **kwargs):
    translated = messages().get(message, message)
    return translated.format(*args, **kwargs) if args or kwargs else translated


def option_labeler():
    catalog = messages()
    return lambda option: catalog.get(option, option)


def weekday(day):
    return f"週{day}" if current_language() == DEFAULT_LANGUAGE else tr(f"星期{day}")


def course_title(course):
    if current_language() != DEFAULT_LANGUAGE and course.get("course_english_name"):
        return course["course_english_name"]
    return course["course_name"]


def activity_label(activity):
    if activity.startswith("📖 正在上") and activity.endswith("課"):
        return tr("📖 正在上{0}課", activity.removeprefix("📖 正在上").removesuffix("課"))
    return tr(activity)


def wait_label(minutes, zero="即將發車"):
    if minutes < 1:
        return tr(zero)
    if minutes < 60:
        return tr("{0} 分鐘後", minutes)
    hours, minutes = divmod(minutes, 60)
    return tr("{0} 小時 {1} 分後", hours, minutes) if minutes else tr("{0} 小時後", hours)
