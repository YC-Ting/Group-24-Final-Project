"""Best-effort 15-second location sharing while the web app stays open."""

import math
import time
from datetime import datetime, timezone

import streamlit as st
from streamlit_autorefresh import st_autorefresh
from streamlit_js_eval import get_geolocation
from supabase import create_client

from services import schedule, user_store
from services.campus_places import load_places
from services.presence_status import DEFAULT_MATCH_RADIUS_M, infer_activity


UPDATE_SECONDS = 15
ONLINE = "在線"
INVISIBLE = "隱身"


@st.cache_resource
def _db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


@st.cache_data(ttl=60, show_spinner=False)
def _selected_courses(email: str, revision: float) -> list[dict]:
    del revision
    selected, custom = user_store.load(email)
    catalogue = schedule.load_courses()
    all_courses = {**catalogue, **custom}
    return [all_courses[code] for code in selected if code in all_courses]


def _profile_id(email: str) -> str | None:
    state = st.session_state
    if state.get("presence_email") != email:
        state["presence_email"] = email
        state.pop("presence_user_id", None)
        state.pop("last_published", None)
    if not state.get("presence_user_id"):
        rows = _db().table("profiles").select("id").eq("email", email).execute().data
        if rows:
            state["presence_user_id"] = rows[0]["id"]
    return state.get("presence_user_id")


def _remove_presence(user_id: str) -> None:
    _db().table("presence").delete().eq("user_id", user_id).execute()
    state = st.session_state
    state["presence_hidden"] = True
    state.pop("last_published", None)
    state.pop("last_gps", None)
    state.pop("last_gps_accuracy", None)
    state.pop("gps_sample_bucket", None)
    state["visible_activity"] = INVISIBLE


def logout_and_hide() -> None:
    user_id = st.session_state.get("presence_user_id")
    if user_id:
        try:
            _remove_presence(user_id)
        except Exception:
            pass
    st.session_state["share_mode"] = INVISIBLE
    st.logout()


def toggle_share_mode() -> None:
    current = st.session_state.get("share_mode", ONLINE)
    st.session_state["share_mode"] = INVISIBLE if current == ONLINE else ONLINE


def _activity(lat: float, lon: float, accuracy: float | None, email: str) -> str:
    state = st.session_state
    choice = state.get("activity_choice", "自動判斷")
    if choice == "只顯示在線":
        return ONLINE
    if choice == "自訂文字":
        return (state.get("custom_activity") or "").strip()[:30] or ONLINE
    try:
        courses = _selected_courses(email, float(state.get("schedule_revision", 0)))
        return infer_activity(
            lat, lon, accuracy, courses, load_places(), datetime.now(timezone.utc),
            float(state.get("match_radius_m", DEFAULT_MATCH_RADIUS_M)),
        )
    except Exception:
        return ONLINE


def track_presence() -> None:
    """Run before page navigation so sharing continues on other app pages."""
    if not st.user.is_logged_in:
        return
    state = st.session_state
    state.setdefault("share_mode", ONLINE)
    state.setdefault("activity_choice", "自動判斷")
    state.setdefault("match_radius_m", DEFAULT_MATCH_RADIUS_M)
    email = str(st.user.email or "").lower()
    if not email:
        return
    try:
        user_id = _profile_id(email)
        if not user_id:
            return
        if state["share_mode"] == INVISIBLE:
            if not state.get("presence_hidden"):
                _remove_presence(user_id)
            return

        state["presence_hidden"] = False
        st_autorefresh(interval=UPDATE_SECONDS * 1000, key="presence_heartbeat")
        bucket = int(time.time() // UPDATE_SECONDS)
        with st.container(key="gps_probe"):
            result = get_geolocation(component_key=f"presence_geo_{bucket}")
        if result and result.get("error"):
            state["gps_error"] = result["error"].get("message") or "定位失敗"
            if state.get("last_published"):
                _remove_presence(user_id)
            return
        if result and result.get("coords"):
            coords = result["coords"]
            lat, lon = float(coords["latitude"]), float(coords["longitude"])
            accuracy = float(coords["accuracy"]) if coords.get("accuracy") is not None else None
            if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
                return
            if accuracy is not None and (not math.isfinite(accuracy) or accuracy < 0):
                accuracy = None
            state["last_gps"] = (lat, lon)
            state["last_gps_accuracy"] = accuracy
            state["gps_sample_bucket"] = bucket
            state.pop("gps_error", None)

        if state.get("gps_sample_bucket") != bucket:
            return
        lat, lon = state["last_gps"]
        activity = _activity(lat, lon, state.get("last_gps_accuracy"), email)
        signature = (bucket, activity)
        if state.get("last_published") == signature:
            return
        _db().table("presence").upsert({
            "user_id": user_id,
            "lat": lat,
            "lon": lon,
            "activity": activity,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }).execute()
        state["last_published"] = signature
        state["visible_activity"] = activity
        state["last_publish_time"] = time.time()
    except Exception as exc:
        state["gps_error"] = str(exc)
