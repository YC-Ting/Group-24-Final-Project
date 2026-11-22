from datetime import datetime, timezone
from functools import lru_cache


def _db():
    import streamlit as st

    return _client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


@lru_cache(maxsize=1)
def _client(url, key):
    from supabase import create_client

    return create_client(url, key)


def load(email, db=None):
    """回傳 (已選課程代碼 list, 自訂課程 dict)"""
    res = (db if db is not None else _db()).table("user_schedules").select("*").eq("email", email).execute()
    if res.data:
        row = res.data[0]
        schedule = row["schedule"] if isinstance(row["schedule"], list) else []
        custom = row["custom_courses"] if isinstance(row["custom_courses"], dict) else {}
        return schedule, custom
    return [], {}


def save(email, my_courses, custom, db=None):
    (db if db is not None else _db()).table("user_schedules").upsert({
        "email": email,
        "schedule": my_courses,
        "custom_courses": custom,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).execute()
