"""Shared visual language and navigation for the campus app."""

import html

import streamlit as st


PAGES = (
    ("map", "◎ 地圖", "pages/4_Map.py"),
    ("schedule", "▦ 課表", "pages/1_Schedule.py"),
    ("commute", "↗ 通勤", "pages/3_Commute.py"),
    ("expense", "＄ 分帳", "pages/2_Expense.py"),
)


def inject_app_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --campus-bg: #f4f7f3;
            --campus-surface: #ffffff;
            --campus-ink: #18352f;
            --campus-muted: #60776d;
            --campus-green: #176b58;
            --campus-soft: #e5f1e9;
            --campus-border: #dce8df;
            --campus-blue: #356fd2;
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
            padding: 34px 32px 124px;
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
            background: linear-gradient(120deg, #fff 0%, #f3f9f4 100%);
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
            background: white;
            box-shadow: var(--campus-shadow);
        }
        .campus-login-art {
            position: relative;
            height: 210px;
            margin-bottom: 22px;
            overflow: hidden;
            border-radius: 19px;
            background: #e8efe9;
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
            border: 5px solid #719486;
            border-radius: 6px;
            background: #a8c2b0;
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
            background: linear-gradient(145deg, #fff, #ebf5ee);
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
            background: white;
        }
        .campus-feature span { display: block; color: var(--campus-green); font-size: 12px; font-weight: 800; }
        .campus-feature strong { display: block; margin-top: 8px; font-size: 17px; }
        .campus-feature p { margin: 5px 0 0; color: var(--campus-muted); font-size: 13px; }
        .st-key-app_navigation,
        .st-key-app_menu {
            position: fixed;
            z-index: 90;
            left: 50%;
            transform: translateX(-50%);
            width: min(560px, calc(100vw - 32px));
            padding: 8px;
            border: 1px solid var(--campus-border);
            border-radius: 20px;
            background: #ffffff;
            box-shadow: 0 14px 44px rgba(24, 53, 47, .17);
        }
        .st-key-app_navigation { bottom: 18px; }
        .st-key-app_menu {
            bottom: 94px;
            padding: 22px;
            z-index: 100;
        }
        .campus-menu-scrim {
            position: fixed;
            z-index: 95;
            inset: 0;
            background: rgba(13, 38, 40, .26);
            pointer-events: none;
        }
        .st-key-app_navigation [data-testid="stHorizontalBlock"],
        .st-key-app_menu [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 5px;
        }
        .st-key-app_navigation [data-testid="stColumn"],
        .st-key-app_menu [data-testid="stColumn"] {
            flex: 1 1 0 !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .st-key-app_navigation button {
            width: 100%;
            min-height: 48px;
            border: 0;
            border-radius: 13px;
            background: transparent;
            color: var(--campus-muted);
            font-size: 13px;
            font-weight: 700;
            white-space: nowrap;
        }
        .st-key-app_navigation button:disabled {
            background: var(--campus-soft);
            color: var(--campus-green);
            opacity: 1;
        }
        .st-key-app_menu h3 { margin: 0 0 2px; font-size: 19px; }
        .st-key-app_menu p { margin: 0 0 14px; color: var(--campus-muted); font-size: 13px; }
        .st-key-app_menu button {
            width: 100%;
            min-height: 68px;
            border: 0;
            border-radius: 15px;
            background: #edf4f0;
            color: var(--campus-ink);
            font-weight: 700;
        }
        .st-key-app_menu button:disabled { color: var(--campus-green); opacity: 1; }
        @media (max-width: 640px) {
            [data-testid="stMainBlockContainer"] { padding: 16px 16px 112px; }
            .st-key-page_header { padding: 20px; border-radius: 22px; }
            .st-key-app_navigation {
                bottom: 0;
                width: 100vw;
                border-radius: 20px 20px 0 0;
                padding: 8px 10px max(8px, env(safe-area-inset-bottom));
            }
            .st-key-app_navigation button { font-size: 12px; }
            .st-key-app_menu {
                bottom: calc(72px + env(safe-area-inset-bottom));
                width: 100vw;
                border-radius: 22px 22px 0 0;
            }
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
            '<div class="campus-eyebrow">CAMPUS LIFE / '
            f'{html.escape(section)}</div>'
            f'<div class="campus-page-title">{html.escape(title)}</div>'
            f'<div class="campus-page-subtitle">{html.escape(subtitle)}</div>',
            unsafe_allow_html=True,
        )


def login_prompt(title: str, subtitle: str) -> None:
    with st.container(key="login_card"):
        st.markdown(
            '<div class="campus-login-art">'
            '<div class="campus-login-building one"></div>'
            '<div class="campus-login-building two"></div>'
            '<div class="campus-login-pin">我</div></div>'
            f'<div class="campus-login-title">{html.escape(title)}</div>'
            f'<div class="campus-login-copy">{html.escape(subtitle)}</div>',
            unsafe_allow_html=True,
        )
        st.button("使用 Google 登入", type="primary", on_click=st.login, width="stretch")


def bottom_navigation(active: str) -> None:
    menu_key = f"menu_open_{active}"
    with st.container(key="app_navigation"):
        map_column, menu_column = st.columns(2)
        with map_column:
            if st.button("◎ 地圖", key=f"nav_map_{active}", disabled=active == "map", width="stretch"):
                st.switch_page("pages/4_Map.py")
        with menu_column:
            if st.button("▦ 功能選單", key=f"nav_menu_{active}", width="stretch"):
                st.session_state[menu_key] = not st.session_state.get(menu_key, False)
                st.rerun()

    if st.session_state.get(menu_key, False):
        st.markdown('<div class="campus-menu-scrim"></div>', unsafe_allow_html=True)
        with st.container(key="app_menu"):
            st.markdown("### 前往其他功能\n從這裡切換校園生活工具")
            destinations = (*PAGES[1:], ("friends", "♙ 好友設定", "pages/4_Map.py"))
            first_row = st.columns(2)
            second_row = st.columns(2)
            for column, (slug, label, path) in zip((*first_row, *second_row), destinations):
                with column:
                    if st.button(label, key=f"menu_{active}_{slug}", disabled=slug == active, width="stretch"):
                        st.session_state[menu_key] = False
                        if slug == "friends":
                            st.session_state["map_menu_open"] = True
                            st.session_state["map_menu_view"] = "friends"
                        st.switch_page(path)
            if st.user.is_logged_in:
                from services.presence_runtime import ONLINE, toggle_share_mode

                current = st.session_state.get("share_mode", ONLINE)
                target = "隱身" if current == ONLINE else "在線"
                st.button(
                    f"目前{current} · 切換為{target}", key=f"visibility_{active}",
                    width="stretch", on_click=toggle_share_mode,
                )
            if st.button("關閉選單", key=f"close_menu_{active}", width="stretch"):
                st.session_state[menu_key] = False
                st.rerun()
