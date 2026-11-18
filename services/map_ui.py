"""Presentation helpers for the map-first Streamlit page."""

import streamlit as st


def inject_map_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --campus-green: #176b58;
            --campus-ink: #18352f;
            --campus-muted: #60776d;
            --campus-map: #e8efe9;
            --campus-tile: #edf4f0;
        }
        .stApp { background: var(--campus-map); }
        [data-testid="stMainBlockContainer"] {
            max-width: none !important;
            padding: 0 !important;
        }
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        [data-testid="stSidebar"] { display: none; }

        .st-key-map_canvas { width: 100%; height: 100dvh; overflow: hidden; }
        .st-key-map_canvas [data-testid="stDeckGlJsonChart"],
        .st-key-map_canvas iframe {
            height: 100dvh !important;
            min-height: 0 !important;
        }

        .st-key-map_topbar {
            position: fixed;
            z-index: 100;
            top: max(18px, env(safe-area-inset-top));
            left: 50%;
            transform: translateX(-50%);
            width: min(430px, calc(100vw - 32px));
            padding: 13px 16px;
            border: 1px solid rgba(220, 232, 223, .95);
            border-radius: 19px;
            background: rgba(255, 255, 255, .97);
            box-shadow: 0 12px 36px rgba(25, 54, 44, .14);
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
            flex: 0 0 48px !important;
            width: 48px !important;
            min-width: 48px !important;
        }
        .st-key-map_topbar p { margin: 0; }
        .campus-title {
            color: var(--campus-ink);
            font-size: 19px;
            font-weight: 750;
            line-height: 1.35;
        }
        .campus-subtitle {
            color: var(--campus-muted);
            font-size: 12px;
            margin-top: 2px;
        }
        .st-key-map_topbar [data-testid="stPopover"] button {
            width: 44px;
            min-height: 44px;
            border: 0;
            border-radius: 14px;
            background: #e5f1e9;
            color: var(--campus-green);
            font-size: 22px;
        }
        .st-key-map_topbar [data-testid="stPopover"] button svg { display: none; }

        .campus-map-scrim {
            position: fixed;
            inset: 0;
            z-index: 105;
            background: rgba(13, 38, 40, .32);
            pointer-events: none;
        }
        .campus-map-legend {
            position: fixed;
            z-index: 99;
            top: calc(max(18px, env(safe-area-inset-top)) + 86px);
            left: 50%;
            transform: translateX(-50%);
            display: flex;
            align-items: center;
            gap: 11px;
            width: min(430px, calc(100vw - 32px));
            padding: 9px 12px;
            border: 1px solid rgba(220, 232, 223, .9);
            border-radius: 14px;
            background: rgba(255, 255, 255, .94);
            color: var(--campus-muted);
            font-size: 11px;
            white-space: nowrap;
            box-shadow: 0 5px 18px rgba(25, 54, 44, .08);
        }
        .campus-map-legend span { display: inline-flex; align-items: center; gap: 4px; }
        .campus-map-legend .legend-count { margin-right: auto; color: var(--campus-ink); font-weight: 750; }
        .legend-dot { width: 9px; height: 9px; border-radius: 50%; }
        .legend-me { background: #356fd2; }
        .legend-friend { background: #176b58; }
        .legend-block { width: 9px; height: 9px; border-radius: 2px; background: #b5cbbc; }
        .campus-building-status {
            position: fixed;
            z-index: 99;
            top: calc(max(18px, env(safe-area-inset-top)) + 136px);
            left: 50%;
            transform: translateX(-50%);
            max-width: calc(100vw - 32px);
            padding: 8px 12px;
            border-radius: 12px;
            background: rgba(255, 255, 255, .94);
            color: var(--campus-muted);
            font-size: 12px;
            box-shadow: 0 4px 16px rgba(25, 54, 44, .12);
        }

        .st-key-bottom_nav,
        .st-key-map_menu,
        .st-key-friend_detail {
            position: fixed;
            z-index: 110;
            left: 50%;
            transform: translateX(-50%);
            width: min(430px, 100vw);
            background: rgba(255, 255, 255, .98);
            box-shadow: 0 -5px 24px rgba(25, 54, 44, .13);
        }
        .st-key-bottom_nav {
            bottom: 0;
            min-height: 76px;
            padding: 10px 20px max(10px, env(safe-area-inset-bottom));
        }
        .st-key-bottom_nav [data-testid="stHorizontalBlock"],
        .st-key-menu_tiles [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 12px;
        }
        .st-key-bottom_nav [data-testid="stColumn"],
        .st-key-menu_tiles [data-testid="stColumn"] {
            flex: 1 1 0 !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .st-key-bottom_nav button {
            border: 0;
            background: transparent;
            min-height: 52px;
            color: var(--campus-muted);
            font-size: 13px;
            font-weight: 650;
        }
        .st-key-bottom_nav button:disabled {
            color: var(--campus-green);
            opacity: 1;
        }

        .st-key-map_menu {
            bottom: 0;
            max-height: min(78dvh, 600px);
            overflow-y: auto;
            padding: 10px 20px max(20px, env(safe-area-inset-bottom));
            border-radius: 24px 24px 0 0;
        }
        .st-key-map_menu::before {
            content: "";
            display: block;
            width: 42px;
            height: 5px;
            border-radius: 5px;
            margin: 0 auto 16px;
            background: #b8c8c1;
        }
        .st-key-map_menu h2 {
            color: var(--campus-ink);
            font-size: 22px;
            padding: 0;
        }
        .st-key-map_menu p { color: var(--campus-muted); font-size: 13px; }
        .st-key-menu_tiles button {
            height: 94px;
            border: 0;
            border-radius: 18px;
            background: var(--campus-tile);
            color: var(--campus-ink);
            font-weight: 700;
            text-align: left;
            justify-content: flex-start;
            padding: 18px;
        }
        .st-key-menu_tiles button div,
        .st-key-menu_tiles button p { text-align: left !important; }
        .st-key-menu_tiles button p { font-size: 14px; }
        .st-key-menu_close button {
            border: 0;
            background: transparent;
            color: var(--campus-muted);
            min-height: 44px;
        }

        .st-key-friend_detail {
            bottom: calc(86px + env(safe-area-inset-bottom));
            width: min(398px, calc(100vw - 32px));
            padding: 16px;
            border-radius: 22px;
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
        }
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
        @media (min-width: 720px) {
            .st-key-map_topbar { top: 24px; left: 24px; transform: none; }
            .campus-map-legend { top: 112px; left: 24px; transform: none; }
            .campus-building-status { top: 164px; left: 24px; transform: none; }
            .st-key-bottom_nav, .st-key-map_menu {
                bottom: 24px;
                left: 24px;
                transform: none;
                border-radius: 24px;
            }
            .st-key-friend_detail {
                bottom: 120px;
                left: 24px;
                transform: none;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
