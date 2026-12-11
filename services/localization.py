"""Translate display text without changing saved course names or room codes.

Course titles fall back to the school's English title when no reviewed local
translation exists. Proper names and unknown classroom codes stay intact.
"""

import csv
import re
from functools import lru_cache
from pathlib import Path


DATA = Path(__file__).resolve().parent.parent / "data"
LANGUAGES = {"en", "my", "id"}


@lru_cache
def messages(language):
    if language not in LANGUAGES:
        return {}
    result = {}
    for filename in ("interface_messages.tsv", "place_messages.tsv", "course_messages.tsv"):
        with (DATA / filename).open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source, delimiter="\t"):
                if row.get(language, "").strip():
                    result[row["zh-TW"]] = row[language]
    return result


# The school's bilingual room prefixes, longest first. Match the entire prefix
# rather than stripping Chinese characters, which could lose a room identifier.
ROOM_BUILDINGS = {
    "GEN IV綜四": "第四綜合大樓", "GEN III綜三": "第三綜合大樓",
    "GEN II綜二": "第二綜合大樓", "GEN I綜一": "第一綜合大樓: 行政大樓",
    "LS II生二": "生命科學二館", "LS I生一": "生命科學一館",
    "C.L.Liu炯朗": "劉炯朗館", "EECS資電": "劉炯朗館",
    "DELTA台達": "台達館", "TSMC台積": "台積館", "EDU教": "教育館",
    "ENG I工一": "工程一館", "CHEM II化二": "動機化學實驗室",
    "CHEM化": "化學館", "CHE化工": "化工館", "PHYS物": "物理館",
    "ESS工科": "工科館", "HSS人社": "人文社會館", "COE教院": "竹師教育學院大樓",
    "BMES醫環": "生醫工程與環境科學館", "CII育成": "創新育成中心",
    "MSLAB材實": "材料實驗館", "MS材料": "材料科技館: 工程四館",
    "MXIC旺宏": "旺宏館", "LTM綠能": "綠色低碳能源大樓",
    "NTHU Lab清實": "清華實驗室", "VC虛擬教室": "虛擬教室",
    "SINICA中研院": "中央研究院", "NANDA南": "南大校區",
    "NANDB南": "南大校區", "Nanda南大": "南大校區", "HSS人": "人文社會館",
    "PHYSLAB普實": "普物實驗館", "Stadium網球場": "室外網球場",
    "WT Rm.重訓室": "重量訓練室", "Dance Rm舞蹈教室": "舞蹈教室",
    "SWIM Pl.游泳池": "游泳池", "Gym體適能室": "體適能室", "LIT文學": "文學館",
    "alum Gym校友PE館": "校友體育館", "Old Gym桌球場": "桌球館", "Gym體育館": "體育館",
}
ROOM_PREFIXES = sorted(ROOM_BUILDINGS, key=lambda prefix: -len(prefix))


def classroom_name(room, language):
    if language not in LANGUAGES or not room:
        return room
    catalogue = messages(language)
    translated = []
    for part in room.split("、"):
        compact = re.sub(r"\s+", "", part)
        for prefix in ROOM_PREFIXES:
            if compact.startswith(prefix.replace(" ", "")):
                suffix = compact[len(prefix.replace(" ", "")):]
                # A room/floor identifier must start with a letter or digit.
                if suffix and not re.match(r"[A-Za-z0-9]", suffix) and suffix not in catalogue:
                    continue
                name = ROOM_BUILDINGS[prefix]
                translated.append(catalogue.get(name, name) + (" · " + catalogue.get(suffix, suffix) if suffix else ""))
                break
        else:
            translated.append(catalogue.get(part.strip(), part))
    return " / ".join(translated)


def course_display(course, language):
    """Keep canonical fields for edits; add localized fields for every view."""
    name = course.get("course_name", "")
    official = not str(course.get("course_id", "")).startswith("custom-")
    if language in LANGUAGES and official:
        english = course.get("course_english_name", "").strip()
        name = (messages(language).get(name) if language != "en" else None) or english or name
    return {**course, "display_name": name,
            "display_teacher": (course.get("course_teacher_english_name") if language in LANGUAGES and official else None)
                               or course.get("course_teacher_name", ""),
            "display_classroom": classroom_name(course.get("course_classroom", ""), language)}


def activity_display(activity, language):
    if language not in LANGUAGES:
        return activity
    catalogue = messages(language)
    if activity in catalogue:
        return catalogue[activity]
    match = re.fullmatch(r"正在上(.+)課", activity or "")
    if match:
        # Import lazily so course loading remains independent of display language.
        from services.schedules.schedule import load_courses
        name = match[1]
        course = next((course for course in load_courses().values() if course["course_name"] == name), None)
        title = course_display(course, language)["display_name"] if course else catalogue.get(name, name)
        return catalogue["正在上{0}課"].replace("{0}", title)
    return activity
