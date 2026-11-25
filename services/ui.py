"""Shared visual language and navigation for the campus app."""

import html

import streamlit as st

from services.i18n import translate


NAV_TABS = (
    ("schedule", "行事曆", ":material/calendar_month:"),
    ("expense", "分帳", ":material/account_balance_wallet:"),
    ("map", "地圖", ":material/map:"),
    ("friends", "好友", ":material/group:"),
    ("profile", "個人檔案", ":material/person:"),
)


def inject_app_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --campus-lemon: #e3e17c;
            --campus-lime: #c3dc89;
            --campus-mint: #96caa4;
            --campus-aqua: #96cfc1;
            --campus-bg: #f7f8e9;
            --campus-surface: #fffef8;
            --campus-ink: #253b30;
            --campus-muted: #536b5b;
            --campus-green: #386744;
            --campus-soft: #e7f1d3;
            --campus-border: #dce7cc;
            --campus-shadow: 0 12px 36px rgba(29, 63, 48, .07);
        }
        html, body, .stApp {
            font-family: "Noto Sans TC", "Microsoft JhengHei", sans-serif;
            color: var(--campus-ink);
        }
        .stApp { background: var(--campus-bg); }
        .st-key-gps_probe { height: 0; min-height: 0; overflow: hidden; }
        [data-testid="stMainBlockContainer"] {
            max-width: 1120px;
            padding: 34px 32px calc(126px + env(safe-area-inset-bottom));
        }
        header[data-testid="stHeader"],
        [data-testid="stToolbar"] { display: none !important; }
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        [data-testid="stSidebar"] { display: none; }
        h1, h2, h3 { color: var(--campus-ink); letter-spacing: -.025em; }
        p { line-height: 1.65; }
        .st-key-page_header {
            padding: 24px 28px;
            border: 1px solid var(--campus-border);
            border-radius: 26px;
            background: linear-gradient(120deg, var(--campus-surface), #eef2cb);
            box-shadow: var(--campus-shadow);
            margin-bottom: 18px;
        }
        .campus-eyebrow {
            color: var(--campus-green);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: .16em;
        }
        .campus-page-title {
            font-size: clamp(26px, 4vw, 36px);
            line-height: 1.2;
            font-weight: 800;
            margin: 8px 0 5px;
        }
        .campus-page-subtitle { color: var(--campus-muted); font-size: 14px; }
        .st-key-page_header p { margin: 0; }
        .st-key-login_card {
            max-width: 720px;
            margin: 22px auto 0;
            padding: 28px;
            border: 1px solid var(--campus-border);
            border-radius: 26px;
            background: var(--campus-surface);
            box-shadow: var(--campus-shadow);
        }
        .campus-login-art {
            position: relative;
            height: 210px;
            margin-bottom: 22px;
            overflow: hidden;
            border-radius: 19px;
            background: #eef3d9;
        }
        .campus-login-art::before,
        .campus-login-art::after {
            content: "";
            position: absolute;
            width: 130%;
            height: 25px;
            left: -10%;
            top: 42%;
            transform: rotate(-22deg);
            background: #faf8ee;
        }
        .campus-login-art::after { top: 70%; transform: rotate(28deg); height: 17px; }
        .campus-login-building {
            position: absolute;
            z-index: 1;
            width: 68px;
            height: 52px;
            border: 5px solid var(--campus-green);
            border-radius: 6px;
            background: var(--campus-mint);
            transform: skewY(-9deg);
        }
        .campus-login-building.one { left: 17%; top: 25%; }
        .campus-login-building.two { right: 17%; bottom: 18%; }
        .campus-login-pin {
            position: absolute;
            z-index: 2;
            display: grid;
            place-items: center;
            width: 42px;
            height: 42px;
            left: 48%;
            top: 45%;
            border: 4px solid white;
            border-radius: 50%;
            background: var(--campus-green);
            color: white;
            font-weight: 750;
            box-shadow: 0 4px 15px rgba(23, 107, 88, .22);
        }
        .campus-login-title { font-size: 22px; font-weight: 800; }
        .campus-login-copy { margin: 5px 0 18px; color: var(--campus-muted); font-size: 14px; }
        .st-key-login_card button { width: 100%; min-height: 46px; }
        .campus-section-label {
            color: var(--campus-ink);
            font-size: 17px;
            font-weight: 750;
            margin: 20px 0 10px;
        }
        div[data-testid="stMetric"] {
            border: 1px solid var(--campus-border);
            border-radius: 20px;
            background: var(--campus-surface);
            padding: 16px 20px;
            box-shadow: var(--campus-shadow);
        }
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {
            color: var(--campus-green);
            font-weight: 800;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[data-testid="stVerticalBlock"]),
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--campus-border);
            border-radius: 20px;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 6px;
            border-bottom: 1px solid var(--campus-border);
            overflow-x: auto;
        }
        div[data-testid="stTabs"] button[role="tab"] {
            color: var(--campus-muted);
            font-weight: 650;
            white-space: nowrap;
            border-radius: 12px 12px 0 0;
        }
        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
            color: var(--campus-green) !important;
            background: var(--campus-soft) !important;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            background: var(--campus-green) !important;
        }
        .stButton button[kind="primary"] {
            background: var(--campus-green);
            border-color: var(--campus-green);
            border-radius: 12px;
        }
        .stButton button[kind="secondary"] {
            border-color: var(--campus-border);
            border-radius: 12px;
        }
        div[data-testid="stAlert"] { border-radius: 16px; }
        .campus-empty-state {
            max-width: 720px;
            margin: 18px auto 24px;
            padding: 44px 36px;
            text-align: center;
            border: 1px solid var(--campus-border);
            border-radius: 28px;
            background: linear-gradient(145deg, var(--campus-surface), var(--campus-soft));
            box-shadow: var(--campus-shadow);
        }
        .campus-empty-icon {
            display: grid;
            place-items: center;
            width: 68px;
            height: 68px;
            margin: 0 auto 18px;
            border-radius: 22px;
            background: var(--campus-green);
            color: white;
            font-size: 32px;
            font-weight: 700;
        }
        .campus-empty-state h2 { font-size: 25px; margin: 10px 0; }
        .campus-empty-state p { max-width: 500px; margin: auto; color: var(--campus-muted); }
        .campus-feature-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
        }
        .campus-feature {
            padding: 22px;
            border: 1px solid var(--campus-border);
            border-radius: 20px;
            background: var(--campus-surface);
        }
        .campus-feature span { display: block; color: var(--campus-green); font-size: 12px; font-weight: 800; }
        .campus-feature strong { display: block; margin-top: 8px; font-size: 17px; }
        .campus-feature p { margin: 5px 0 0; color: var(--campus-muted); font-size: 13px; }
        .st-key-app_navigation {
            position: fixed;
            z-index: 110;
            left: 50%;
            bottom: calc(14px + env(safe-area-inset-bottom));
            transform: translateX(-50%);
            width: min(550px, calc(100vw - 24px));
            padding: 6px 9px;
            border: 1px solid var(--campus-border);
            border-radius: 25px;
            background: var(--campus-surface);
            box-shadow: 0 10px 38px #304b3633, inset 0 1px 0 white;
        }
        .st-key-app_navigation [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            align-items: center;
            gap: 4px;
        }
        .st-key-app_navigation [data-testid="stColumn"] {
            flex: 1 1 0 !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .st-key-app_navigation [data-testid="stPageLink-NavLink"] {
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 2px;
            min-height: 54px;
            padding: 4px 0;
            border-radius: 17px;
            color: var(--campus-muted);
        }
        .st-key-app_navigation [data-testid="stPageLink-NavLink"] p {
            margin: 0;
            font-size: 11px;
            font-weight: 700;
            line-height: 1.25;
            overflow-wrap: anywhere;
            text-align: center;
        }
        .st-key-app_navigation [data-testid="stIconMaterial"] {
            width: 21px;
            height: 21px;
            color: inherit;
            font-size: 21px;
        }
        .st-key-app_navigation [data-testid="stPageLink-NavLink"]:hover {
            background: var(--campus-soft);
            color: var(--campus-ink);
        }
        .st-key-app_navigation [data-testid="stPageLink-NavLink"]:focus-visible {
            outline: 2px solid var(--campus-green);
            outline-offset: 2px;
        }
        .st-key-app_navigation .st-key-active_tab [data-testid="stPageLink-NavLink"] {
            background: var(--campus-soft);
            color: var(--campus-green);
        }
        .st-key-app_navigation [data-testid="stColumn"]:nth-child(3) [data-testid="stPageLink-NavLink"] {
            width: 60px;
            max-width: 100%;
            min-height: 0;
            aspect-ratio: 1;
            margin: auto;
            transform: translateY(-13px);
            border: 3px solid var(--campus-surface);
            border-radius: 50%;
            background: var(--campus-mint);
            color: var(--campus-ink);
            box-shadow: 0 4px 13px #304b3640;
        }
        .st-key-app_navigation [data-testid="stColumn"]:nth-child(3) .st-key-active_tab [data-testid="stPageLink-NavLink"],
        .st-key-app_navigation [data-testid="stColumn"]:nth-child(3) [data-testid="stPageLink-NavLink"]:hover {
            background: var(--campus-lime);
        }
        .profile-avatar {
            display: inline-grid;
            place-items: center;
            overflow: hidden;
            border-radius: 50%;
            background: var(--campus-mint);
            color: var(--campus-ink);
            font-weight: 750;
        }
        .profile-avatar img { width: 100%; height: 100%; object-fit: cover; }
        [class*="st-key-friend_row_"] [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 10px;
        }
        [class*="st-key-friend_row_"] [data-testid="stColumn"]:first-child {
            flex: 0 0 40px !important;
            min-width: 40px !important;
        }
        [class*="st-key-friend_row_"] [data-testid="stColumn"]:last-child {
            flex: 1 1 0 !important;
            min-width: 0 !important;
        }
        @media (max-width: 640px) {
            [data-testid="stMainBlockContainer"] { padding: 16px 16px calc(112px + env(safe-area-inset-bottom)); }
            .st-key-page_header { padding: 20px; border-radius: 22px; }
            .st-key-app_navigation { bottom: calc(8px + env(safe-area-inset-bottom)); }
            div[data-testid="stTabs"] [data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
            }
            div[data-testid="stTabs"] [data-testid="stColumn"] {
                width: 100% !important;
                flex: 1 1 auto !important;
            }
            .campus-empty-state { padding: 34px 22px; }
            .campus-feature-grid { grid-template-columns: 1fr; gap: 9px; }
            .campus-feature { padding: 16px 20px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(section: str, title: str, subtitle: str) -> None:
    with st.container(key="page_header"):
        st.markdown(
            f'<div class="campus-eyebrow">{html.escape(translate(section))}</div>'
            f'<div class="campus-page-title">{html.escape(translate(title))}</div>'
            f'<div class="campus-page-subtitle">{html.escape(translate(subtitle))}</div>',
            unsafe_allow_html=True,
        )


def login_prompt(title: str, subtitle: str) -> None:
    with st.container(key="login_card"):
        st.markdown(
            '<div class="campus-login-art">'
            '<div class="campus-login-building one"></div>'
            '<div class="campus-login-building two"></div>'
            '<div class="campus-login-pin" aria-hidden="true">●</div></div>'
            f'<div class="campus-login-title">{html.escape(translate(title))}</div>'
            f'<div class="campus-login-copy">{html.escape(translate(subtitle))}</div>',
            unsafe_allow_html=True,
        )
        st.button(translate("使用 Google 登入"), type="primary", on_click=st.login, width="stretch")


def bottom_navigation(pages: dict, current_page) -> None:
    with st.container(key="app_navigation"):
        for column, (slug, label, icon) in zip(st.columns(5), NAV_TABS):
            with column:
                page = pages[slug]
                active = page.url_path == current_page.url_path
                with st.container(key="active_tab" if active else f"tab_{slug}"):
                    st.page_link(page, label=translate(label), icon=icon, width="stretch")
