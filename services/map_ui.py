"""Presentation helpers for the map-first Streamlit page."""

import streamlit as st


def inject_map_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --campus-green: #19735b;
            --campus-ink: #1d352d;
            --campus-muted: #60736b;
            --campus-map: #eff3ed;
            --campus-tile: #eef4ee;
        }
        html, body, #root, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            height: 100% !important;
            min-height: 0 !important;
            background: #a7b99e !important;
        }
        html, body { margin: 0; }
        .stApp { overflow: hidden; }
        [data-testid="stMainBlockContainer"] {
            max-width: none !important;
            padding: 0 !important;
            margin: 0 !important;
            min-height: 100dvh !important;
        }
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        [data-testid="stSidebar"] { display: none; }

        .st-key-map_canvas {
            position: fixed;
            inset: 0;
            z-index: 1;
            width: 100%;
            overflow: hidden;
        }
        .st-key-map_canvas > div,
        .st-key-map_canvas [data-testid="stCustomComponentV2"],
        .st-key-map_canvas [data-testid="stComponentV2"] {
            height: 100vh !important;
            height: 100dvh !important;
            min-height: 0 !important;
        }

        .st-key-map_topbar {
            position: fixed;
            z-index: 100;
            top: max(16px, env(safe-area-inset-top));
            left: 16px;
            width: min(328px, calc(100vw - 32px));
            box-sizing: border-box;
            padding: 11px 12px 12px;
            border: 1px solid rgba(255, 255, 255, .9);
            border-radius: 18px;
            background: rgba(255, 255, 255, .92);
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
            flex: 0 0 82px !important;
            width: 82px !important;
            min-width: 82px !important;
        }
        .st-key-map_topbar p { margin: 0; }
        .st-key-map_topbar [data-testid="stMarkdown"],
        .st-key-map_topbar [data-testid="stElementContainer"]:has(.campus-heading) {
            height: auto !important;
            min-height: 55px !important;
        }
        .campus-heading { display: grid; gap: 3px; }
        .campus-eyebrow {
            color: #71877a;
            font-size: 9px;
            font-weight: 800;
            letter-spacing: .13em;
            line-height: 1.2;
        }
        .campus-title {
            color: var(--campus-ink);
            font-size: 17px;
            font-weight: 800;
            line-height: 1.28;
        }
        .campus-subtitle {
            color: var(--campus-muted);
            font-size: 11px;
            line-height: 1.45;
        }
        .st-key-map_topbar [data-testid="stPopover"] > button,
        .st-key-map_topbar button[data-testid="stPopoverButton"] {
            box-sizing: border-box;
            width: 100%;
            min-height: 44px;
            padding: 0 7px;
            white-space: nowrap;
            border: 1px solid #dce9df;
            border-radius: 13px;
            background: #f1f7f1;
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

        .st-key-map_menu_backdrop {
            position: fixed;
            inset: 0;
            z-index: 105;
        }
        .st-key-map_menu_backdrop button,
        .st-key-map_menu_backdrop button:is(:hover, :active, :focus) {
            position: fixed;
            inset: 0;
            width: 100%;
            height: 100%;
            padding: 0;
            border: 0;
            border-radius: 0;
            background: rgba(13, 38, 40, .32);
        }
        .st-key-map_menu_backdrop button > div {
            position: absolute;
            width: 1px;
            height: 1px;
            overflow: hidden;
            clip-path: inset(50%);
        }
        .campus-map-legend {
            position: fixed;
            z-index: 99;
            top: calc(max(16px, env(safe-area-inset-top)) + 90px);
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
            white-space: nowrap;
            box-shadow: 0 4px 18px rgba(25, 54, 44, .08);
        }
        .campus-map-legend span { color: var(--campus-ink); font-weight: 700; }
        .legend-dot { width: 8px; height: 8px; border-radius: 50%; background: #19735b; }
        .campus-building-status {
            position: fixed;
            z-index: 99;
            top: calc(max(16px, env(safe-area-inset-top)) + 130px);
            left: 16px;
            max-width: calc(100vw - 32px);
            padding: 8px 12px;
            border-radius: 12px;
            background: rgba(255, 255, 255, .94);
            color: var(--campus-muted);
            font-size: 12px;
            box-shadow: 0 4px 16px rgba(25, 54, 44, .12);
        }

        .campus-map-attribution {
            position: fixed;
            z-index: 95;
            right: 10px;
            bottom: calc(82px + env(safe-area-inset-bottom));
            padding: 4px 7px;
            border-radius: 7px;
            background: rgba(255, 255, 255, .78);
            color: #66776d;
            font-size: 9px;
            line-height: 1.2;
        }
        .campus-map-attribution a { color: inherit; text-decoration: none; }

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
            position: fixed;
            z-index: 110;
            bottom: calc(10px + env(safe-area-inset-bottom));
            left: 50%;
            transform: translateX(-50%);
            width: 62px;
            padding: 0;
            background: transparent;
        }
        .st-key-menu_tiles [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 10px;
        }
        .st-key-menu_tiles [data-testid="stColumn"] {
            flex: 1 1 0 !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .st-key-bottom_nav button {
            position: relative;
            width: 62px !important;
            height: 62px;
            min-height: 62px;
            padding: 0;
            border: 2px solid #f0f8f1;
            border-radius: 50%;
            background: #176b58;
            color: #f8f5e9;
            box-shadow: 0 7px 22px #173f3359;
        }
        .st-key-bottom_nav button:hover { background: #115a49; color: #fff; border-color: #fff; }
        .st-key-bottom_nav button:focus-visible { outline: 3px solid #dfb66a; outline-offset: 3px; }
        .st-key-bottom_nav button > div {
            position: absolute;
            width: 1px;
            height: 1px;
            overflow: hidden;
            clip-path: inset(50%);
            white-space: nowrap;
        }
        /* NTHU Friends: two friends and the NTHU initial. */
        .st-key-bottom_nav button::before {
            content: "";
            position: absolute;
            width: 34px;
            height: 28px;
            top: 9px;
            left: 12px;
            background:
                radial-gradient(circle at 10px 7px, #fff6df 4px, transparent 4.6px),
                radial-gradient(circle at 23px 9px, #d0e9d6 3.5px, transparent 4.1px),
                radial-gradient(ellipse 8px 6px at 10px 20px, #fff6df 95%, transparent 100%),
                radial-gradient(ellipse 7px 5px at 23px 21px, #d0e9d6 95%, transparent 100%);
        }
        .st-key-bottom_nav button::after {
            content: "";
            position: absolute;
            bottom: 7px;
            left: 50%;
            transform: translateX(-50%);
            width: 8px;
            height: 8px;
            background:
                linear-gradient(#fff6df, #fff6df) left / 2px 100% no-repeat,
                linear-gradient(#fff6df, #fff6df) right / 2px 100% no-repeat,
                linear-gradient(56deg, transparent 42%, #fff6df 43% 57%, transparent 58%);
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
            overflow: hidden;
        }
        .friend-avatar img { width: 100%; height: 100%; object-fit: cover; }
        .profile-avatar {
            display: inline-grid; place-items: center; overflow: hidden; border-radius: 50%;
            background: #e4eee8; color: var(--campus-green); font-weight: 750;
        }
        .profile-avatar img { width: 100%; height: 100%; object-fit: cover; }
        .st-key-map_menu [class*="st-key-friend_row_"] [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 10px;
        }
        .st-key-map_menu [class*="st-key-friend_row_"] [data-testid="stColumn"]:first-child {
            flex: 0 0 40px !important;
            min-width: 40px !important;
        }
        .st-key-map_menu [class*="st-key-friend_row_"] [data-testid="stColumn"]:last-child {
            flex: 1 1 0 !important;
            min-width: 0 !important;
        }
        .st-key-map_menu [class*="st-key-friend_row_"] button { min-height: 44px; justify-content: flex-start; }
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
                width: min(328px, calc(100vw - 24px));
                padding: 10px 11px 12px;
            }
            .campus-map-legend {
                top: calc(98px + env(safe-area-inset-top));
                left: max(12px, env(safe-area-inset-left));
            }
            .st-key-map_menu {
                padding: 10px 14px calc(14px + env(safe-area-inset-bottom));
                max-height: min(82dvh, 600px);
                overscroll-behavior: contain;
            }
            .st-key-menu_tiles button { height: 72px; padding: 10px; }
        }
        @media (min-width: 720px) {
            .st-key-map_topbar { top: 24px; left: 24px; }
            .campus-map-legend { top: 116px; left: 24px; }
            .campus-building-status { top: 156px; left: 24px; }
            .campus-map-attribution { bottom: 12px; right: 14px; }
            .st-key-map_menu {
                top: 50%;
                bottom: auto;
                transform: translate(-50%, -50%);
                width: min(430px, calc(100vw - 48px));
                border-radius: 24px;
            }
            .st-key-friend_detail {
                bottom: 92px;
                left: 24px;
                transform: none;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
