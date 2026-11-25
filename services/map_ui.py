"""Presentation helpers for the map-first Streamlit page."""

import base64
import html
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from services.i18n import translate


_PREVIEW_PATH = Path(__file__).resolve().parent.parent / "static" / "campus-preview.webp"
_PREVIEW_URL = "data:image/webp;base64," + base64.b64encode(_PREVIEW_PATH.read_bytes()).decode("ascii")


def fullscreen_map_url() -> str | None:
    address = urlsplit(st.context.url or "")
    if address.scheme == "https" and (address.hostname or "").endswith(".streamlit.app"):
        return f"https://{address.hostname}/~/+/"
    return None


def open_fullscreen_map() -> None:
    if fullscreen_map_url() is None:
        return
    st.html(
        """
        <script>
        (() => {
          const destination = new URL('/~/+/', window.location.origin);
          const attempt = 'nthu-friends-fullscreen-attempt';
          try {
            const topWindow = window.top;
            let topPath = null;
            try { topPath = topWindow.location.pathname; } catch { /* Cross-origin frame. */ }
            if (topPath === destination.pathname) {
              window.sessionStorage.removeItem(attempt);
              return;
            }
            if (window.sessionStorage.getItem(attempt)) return;
            window.sessionStorage.setItem(attempt, '1');
            topWindow.location.replace(destination.href);
          } catch {
            // Cross-origin or sandboxed frames may require the link in map settings.
          }
        })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def inject_map_css() -> None:
    st.markdown(
        """
        <style>
        html, body, #root, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            height: 100% !important;
            min-height: 0 !important;
            background-color: #eef0d3 !important;
        }
        html, body { margin: 0; }
        .stApp { position: fixed; inset: 0; overflow: hidden; }
        .campus-map-fallback {
            position: fixed;
            inset: 0;
            z-index: 1;
            overflow: hidden;
            pointer-events: none;
            background: #eef0d3;
        }
        .campus-map-fallback img {
            display: block;
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        .campus-map-fallback-label {
            position: absolute;
            right: 12px;
            bottom: calc(90px + env(safe-area-inset-bottom));
            padding: 6px 9px;
            border-radius: 9px;
            background: var(--campus-surface);
            color: var(--campus-ink);
            font-size: 12px;
        }
        [data-testid="stMainBlockContainer"] {
            max-width: none !important;
            padding: 0 !important;
            margin: 0 !important;
            min-height: 100% !important;
        }
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        [data-testid="stSidebar"] { display: none; }

        .st-key-map_canvas {
            position: fixed;
            inset: 0;
            z-index: 2;
            width: 100%;
            overflow: hidden;
        }
        .st-key-map_canvas,
        .st-key-map_canvas > div,
        .st-key-map_canvas [data-testid="stCustomComponentV2"],
        .st-key-map_canvas [data-testid="stComponentV2"] {
            height: 100% !important;
            min-height: 0 !important;
        }

        .st-key-map_topbar {
            position: fixed;
            z-index: 100;
            top: max(16px, env(safe-area-inset-top));
            left: 16px;
            width: min(252px, calc(100vw - 32px));
            box-sizing: border-box;
            padding: 11px 12px 12px;
            border: 1px solid rgba(255, 255, 255, .9);
            border-radius: 18px;
            background: color-mix(in srgb, var(--campus-surface) 93%, transparent);
            backdrop-filter: blur(18px);
            box-shadow: 0 8px 28px rgba(30, 55, 42, .11);
        }
        .st-key-map_topbar [data-testid="stHorizontalBlock"] {
            align-items: center;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
        }
        .st-key-map_topbar [data-testid="stColumn"]:first-child {
            flex: 1 1 auto !important;
            width: auto !important;
            min-width: 0 !important;
        }
        .st-key-map_topbar [data-testid="stColumn"]:last-child {
            flex: 0 0 104px !important;
            width: 104px !important;
            min-width: 104px !important;
        }
        .st-key-map_topbar p { margin: 0; }
        .campus-title {
            color: var(--campus-ink);
            font-size: 17px;
            font-weight: 800;
            line-height: 1.28;
        }
        .st-key-map_topbar [data-testid="stPopover"] > button,
        .st-key-map_topbar button[data-testid="stPopoverButton"] {
            box-sizing: border-box;
            width: 100%;
            min-height: 44px;
            padding: 0 7px;
            white-space: normal;
            border: 1px solid var(--campus-border);
            border-radius: 13px;
            background: var(--campus-soft);
            color: var(--campus-green);
            font-size: 13px;
        }
        .st-key-map_topbar button[data-testid="stPopoverButton"] > svg { flex-shrink: 0; width: 13px; }
        [data-testid="stPopoverBody"]:has(.st-key-map_settings) {
            width: min(340px, calc(100vw - 24px)) !important;
            max-height: min(64dvh, 480px);
            overflow-y: auto;
            overscroll-behavior: contain;
            border-radius: 18px;
        }
        .st-key-map_settings { gap: 10px !important; }
        .st-key-map_settings h4 { margin: 0; padding: 0; color: var(--campus-ink); font-size: 15px; }
        .st-key-map_settings [data-testid="stMarkdown"]:has(h4) { min-height: 23px; }
        .st-key-map_settings hr { margin: 3px 0; }
        .st-key-map_settings [data-baseweb="select"] { min-height: 42px; }
        .st-key-map_settings [role="radiogroup"] { gap: 16px; }

        .campus-map-legend {
            position: fixed;
            z-index: 99;
            top: calc(max(16px, env(safe-area-inset-top)) + 78px);
            left: 16px;
            display: inline-flex;
            align-items: center;
            gap: 7px;
            width: max-content;
            max-width: calc(100vw - 32px);
            padding: 7px 11px;
            border: 1px solid rgba(255, 255, 255, .88);
            border-radius: 999px;
            background: rgba(255, 255, 255, .9);
            backdrop-filter: blur(14px);
            color: var(--campus-muted);
            font-size: 11px;
            overflow-wrap: anywhere;
            box-shadow: 0 4px 18px rgba(25, 54, 44, .08);
        }
        .campus-map-legend span { color: var(--campus-ink); font-weight: 700; }
        .legend-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--campus-green); }
        .st-key-friend_detail {
            position: fixed;
            z-index: 105;
            left: 50%;
            bottom: calc(104px + env(safe-area-inset-bottom));
            transform: translateX(-50%);
            width: min(398px, calc(100vw - 32px));
            padding: 16px;
            border-radius: 22px;
            background: var(--campus-surface);
            box-shadow: 0 5px 24px #304b3625;
        }
        .st-key-friend_detail p { margin: 0; }
        .st-key-friend_detail .friend-summary {
            display: flex;
            align-items: center;
            gap: 12px;
        }
        .st-key-friend_detail .friend-avatar {
            flex: 0 0 48px;
            width: 48px;
            height: 48px;
            border-radius: 50%;
            display: grid;
            place-items: center;
            background: var(--campus-green);
            color: white;
            font-size: 18px;
            font-weight: 700;
            overflow: hidden;
        }
        .friend-avatar img { width: 100%; height: 100%; object-fit: cover; }
        .st-key-friend_detail .friend-name {
            color: var(--campus-ink);
            font-size: 18px;
            font-weight: 700;
        }
        .st-key-friend_detail .friend-activity {
            color: #37584c;
            font-size: 14px;
            margin-top: 4px;
        }
        .st-key-friend_detail .friend-updated {
            color: #75897f;
            font-size: 12px;
            margin-top: 6px;
        }
        @media (max-width: 719px) {
            .st-key-map_topbar {
                top: calc(8px + env(safe-area-inset-top));
                left: max(12px, env(safe-area-inset-left));
                width: min(252px, calc(100vw - 24px));
                padding: 10px 11px 12px;
            }
            .campus-map-legend {
                top: calc(86px + env(safe-area-inset-top));
                left: max(12px, env(safe-area-inset-left));
            }
        }
        @media (min-width: 720px) {
            .st-key-map_topbar { top: 24px; left: 24px; }
            .campus-map-legend { top: 102px; left: 24px; }
            .st-key-friend_detail {
                left: 24px;
                transform: none;
            }
        }
        </style>
        """
        '<div class="campus-map-fallback">'
        f'<img src="{_PREVIEW_URL}" alt="{html.escape(translate("清華大學校園平面地圖"), quote=True)}">'
        f'<span class="campus-map-fallback-label">{html.escape(translate("2D 校園地圖"))} · © OpenStreetMap</span>'
        '</div>',
        unsafe_allow_html=True,
    )
