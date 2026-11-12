import streamlit as st

from datetime import datetime, timezone

from supabase import create_client


@st.cache_resource
def _db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


def load(email):
    """回傳 (已選課程代碼 list, 自訂課程 dict)"""
    res = _db().table("user_schedules").select("*").eq("email", email).execute()
    if res.data:
        row = res.data[0]
        schedule = row["schedule"] if isinstance(row["schedule"], list) else []
        custom = row["custom_courses"] if isinstance(row["custom_courses"], dict) else {}
        return schedule, custom
    return [], {}


def save(email, my_courses, custom):
    _db().table("user_schedules").upsert({
        "email": email,
        "schedule": my_courses,
        "custom_courses": custom,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).execute()