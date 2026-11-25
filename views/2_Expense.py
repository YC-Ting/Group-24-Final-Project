"""Shared activity ledgers and settlement."""

from collections import Counter
import csv
from datetime import date, datetime
from io import StringIO
import re
from zoneinfo import ZoneInfo

import streamlit as st

from services.i18n import option_labeler, translate
from postgrest.exceptions import APIError
from supabase import create_client

from services.expense_math import (
    MAX_WEIGHT, allocate_shares, calculate_balances, minimize_transfers, parse_money,
)
from services.expense_store import ExpenseStore
from services.ui import login_prompt, page_header


@st.cache_resource
def expense_db():
    key = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY") or st.secrets["SUPABASE_KEY"]
    return create_client(st.secrets["SUPABASE_URL"], key)


def money(cents):
    digits = f"{cents // 100:,}"
    return f"NT${digits}.{cents % 100:02d}" if cents % 100 else f"NT${digits}"


def plain_label(name):
    return re.sub(r"([\\\[\]`*_~])", r"\\\1", name)


def member_labels(profiles):
    counts = Counter(profile["name"] for profile in profiles.values())
    return {uid: f"{row['name']}（{row['friend_code']}）" if counts[row["name"]] > 1 else row["name"]
            for uid, row in profiles.items()}


def notify(message):
    st.session_state["expense_notice"] = message
    st.rerun()


def show_activities(store):
    activities, invites = store.activities()
    if invites:
        st.subheader(translate("待回覆邀請"))
        hosts = store.profiles({activity["owner_id"] for activity in invites})
        for activity in invites:
            aid = activity["id"]
            with st.container(border=True):
                st.text(activity["name"])
                st.caption(translate("來自 {0}", plain_label(hosts.get(activity["owner_id"], {}).get("name") or translate("好友"))))
                yes, no = st.columns(2)
                if yes.button(translate("接受並開啟"), key=f"accept_{aid}", type="primary", width="stretch"):
                    store.respond(aid, True)
                    st.session_state["expense_activity"] = aid
                    notify(translate("已加入活動"))
                if no.button(translate("婉拒"), key=f"decline_{aid}", width="stretch"):
                    store.respond(aid, False)
                    notify(translate("已婉拒邀請"))

    st.subheader(translate("我的活動"))
    with st.expander(translate("＋ 建立活動"), expanded=not bool(activities)):
        with st.form("create_expense_activity", border=False):
            name = st.text_input(translate("活動名稱"), max_chars=60, placeholder=translate("例如：週末聚餐"))
            if st.form_submit_button(translate("建立活動"), type="primary", width="stretch"):
                try:
                    st.session_state["expense_activity"] = store.create_activity(name)
                except ValueError as exc:
                    st.error(translate(str(exc)))
                else:
                    notify(translate("已建立活動"))

    for activity in activities:
        if st.button(plain_label(activity["name"]), icon=":material/receipt_long:",
                     key=f"open_expense_{activity['id']}", width="stretch"):
            st.session_state["expense_activity"] = activity["id"]
            st.rerun()


def entry_form(store, activity_id, labels, entry=None):
    names = sorted(labels, key=lambda person: (labels[person], person))
    token = st.session_state.get("expense_form_revision", 0)
    form_key = f"expense_{activity_id}_{entry['id'] if entry else 'new'}_{token}"
    current = entry or {}
    cents = current.get("amount_cents", 0)
    with st.form(form_key, border=False):
        title = st.text_input(translate("項目名稱"), value=current.get("title", ""), max_chars=60)
        amount = st.text_input(translate("金額（新台幣）"), value=f"{cents // 100}.{cents % 100:02d}" if entry else "",
                               placeholder=translate("例如：480 或 480.50"), max_chars=14)
        payer = current.get("payer_id", store.actor_id)
        payer_id = st.selectbox(translate("付款人"), names, index=names.index(payer),
                                format_func=lambda person: labels[person])
        today = datetime.now(ZoneInfo("Asia/Taipei")).date()
        occurred = st.date_input(translate("支出日期"), value=date.fromisoformat(current["occurred_on"]) if entry else today,
                                 min_value=date(1900, 1, 1), max_value=today)
        st.markdown(translate("**分攤權重**"))
        st.caption(translate("1 是一份、2 是兩份、0 不分攤。全部設 1 就是平均分。"))
        weights = {
            person: st.number_input(labels[person], min_value=0, max_value=MAX_WEIGHT, step=1,
                                    value=current["weights"].get(person, 0) if entry else 1,
                                    key=f"{form_key}_weight_{person}")
            for person in names
        }
        note = st.text_area(translate("備註（選填）"), value=current.get("note", ""), max_chars=300)
        if st.form_submit_button(translate("儲存支出"), type="primary", width="stretch"):
            try:
                store.save_entry(activity_id, title, payer_id, parse_money(amount), weights, occurred, note, entry)
            except ValueError as exc:
                st.error(translate(str(exc)))
            else:
                st.session_state.pop("expense_edit_entry", None)
                st.session_state["expense_form_revision"] = token + 1
                notify(translate("已儲存支出"))


def show_entries(store, activity_id, labels, entries):
    editing = st.session_state.get("expense_edit_entry")
    entry = next((row for row in entries if editing == (row["id"], row["updated_at"])), None)
    if editing and entry is None:
        st.warning(translate("這筆支出已經變更，請重新開啟編輯。"))
        st.session_state.pop("expense_edit_entry", None)
    if entry:
        st.subheader(translate("編輯支出"))
        if st.button(translate("取消編輯")):
            st.session_state.pop("expense_edit_entry", None)
            st.rerun()
        entry_form(store, activity_id, labels, entry)
    else:
        with st.expander(translate("＋ 新增支出"), expanded=not bool(entries)):
            entry_form(store, activity_id, labels)

    if not entries:
        st.caption(translate("還沒有支出。"))
    for item in entries:
        title = f"{item['title']} · {money(item['amount_cents'])}"
        with st.expander(plain_label(title)):
            st.text(translate("{0} · {1} 付款", item['occurred_on'], labels[item['payer_id']]))
            if item["note"]:
                st.text(item["note"])
            shares = allocate_shares(item["amount_cents"], item["weights"])
            for person, weight in item["weights"].items():
                st.text(translate("{0}　權重 {1} · {2}", labels[person], weight, money(shares[person])))
            if item["created_by"] == store.actor_id:
                if st.button(translate("編輯"), key=f"edit_{item['id']}"):
                    st.session_state["expense_edit_entry"] = (item["id"], item["updated_at"])
                    st.rerun()
                with st.popover(translate("作廢"), key=f"void_options_{item['id']}"):
                    st.caption(translate("作廢後，這筆支出會從活動的帳目和結算移除。"))
                    if st.button(translate("確認作廢"), key=f"void_{item['id']}"):
                        store.void_entry(activity_id, item)
                        notify(translate("已作廢支出"))


def transfer_csv(transfers, labels):
    def spreadsheet_text(value):
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else value

    content = StringIO()
    writer = csv.writer(content)
    writer.writerow([translate("付款人"), translate("收款人"), translate("金額（TWD）")])
    for transfer in transfers:
        writer.writerow([spreadsheet_text(labels[transfer.sender]), spreadsheet_text(labels[transfer.recipient]),
                         f"{transfer.cents // 100}.{transfer.cents % 100:02d}"])
    return content.getvalue().encode("utf-8-sig")


def show_settlement(labels, entries):
    balances = calculate_balances(labels, entries)
    settlement = minimize_transfers(balances)
    if not settlement.transfers:
        st.success(translate("目前沒有需要轉帳的款項。"))
        return
    count = len(settlement.transfers)
    if settlement.is_minimum:
        st.subheader(translate("最少需要 {0} 筆轉帳", count))
    else:
        st.subheader(translate("建議轉帳 {0} 筆", count))
        st.caption(translate("這個活動待結算人數較多，清單已合併帳款，仍可能有更少筆的組合。"))
    for transfer in settlement.transfers:
        with st.container(border=True):
            st.text(f"{labels[transfer.sender]} → {labels[transfer.recipient]}")
            st.markdown(f"**{money(transfer.cents)}**")
    with st.expander(translate("每人結算餘額")):
        for person, cents in balances.items():
            label = translate("應收") if cents > 0 else translate("應付") if cents < 0 else translate("已平衡")
            st.text(f"{labels[person]}　{label} {money(abs(cents))}")
    st.download_button(translate("下載轉帳清單"), transfer_csv(settlement.transfers, labels),
                       file_name=translate("活動轉帳清單.csv"), mime="text/csv", on_click="ignore", width="stretch")


def show_members(store, activity, memberships, labels):
    st.text(translate("{0} · 建立者", labels[activity['owner_id']]))
    status_names = {"accepted": translate("已加入"), "pending": translate("等待接受"), "declined": translate("已婉拒")}
    for row in memberships:
        st.text(f"{labels[row['profile_id']]} · {status_names[row['status']]}")
    if activity["owner_id"] != store.actor_id:
        return
    friends = member_labels(store.invited_friends(activity["id"]))
    if not friends:
        st.caption(translate("沒有可邀請的新好友。"))
        return
    with st.form(f"invite_activity_{activity['id']}", border=False):
        selected = st.multiselect(translate("邀請好友"), sorted(friends, key=friends.get), format_func=friends.__getitem__)
        if st.form_submit_button(translate("送出邀請"), type="primary", width="stretch"):
            try:
                store.invite(activity["id"], selected)
            except ValueError as exc:
                st.error(translate(str(exc)))
            else:
                notify(translate("已送出活動邀請"))


def show_activity(store, activity_id):
    if st.button(translate("← 所有活動"), key="back_to_expense_activities"):
        st.session_state.pop("expense_activity", None)
        st.session_state.pop("expense_edit_entry", None)
        st.rerun()
    activity, memberships, entries = store.ledger(activity_id)
    st.subheader(plain_label(activity["name"]))
    people = {activity["owner_id"]} | {row["profile_id"] for row in memberships}
    labels = member_labels(store.profiles(people))
    for uid in people - labels.keys():
        labels[uid] = translate("未命名成員")
    accepted = {activity["owner_id"]} | {row["profile_id"] for row in memberships if row["status"] == "accepted"}
    active_labels = {person: labels[person] for person in sorted(accepted)}
    st.caption(translate("{0} 位成員 · {1} 筆支出", len(accepted), len(entries)))
    st.metric(translate("活動總支出"), money(sum(item["amount_cents"] for item in entries)))
    view = st.segmented_control(translate("活動頁籤"), ["帳目", "結算", "成員"], default="帳目", width="stretch",
                                format_func=option_labeler(), label_visibility="collapsed", key=f"expense_view_{activity_id}")
    if view == "結算":
        show_settlement(active_labels, entries)
    elif view == "成員":
        show_members(store, activity, memberships, labels)
    else:
        show_entries(store, activity_id, active_labels, entries)


page_header("SHARED EXPENSES", "活動分帳", "各自記帳，最後看誰需要轉給誰")
if not st.user.is_logged_in:
    login_prompt("登入後開始分帳", "登入後可以建立活動、邀請好友並查看結算。")
    st.stop()

try:
    db = expense_db()
    profile = db.table("profiles").select("id").eq("email", st.user.email.lower()).limit(1).execute().data
    if not profile:
        st.info(translate("請先建立校園個人檔案。"))
        if st.button(translate("前往建立個人檔案"), type="primary"):
            st.switch_page("views/Profile.py")
        st.stop()
    store = ExpenseStore(db, profile[0]["id"])
    if notice := st.session_state.pop("expense_notice", None):
        st.success(translate(notice))
    if activity_id := st.session_state.get("expense_activity"):
        show_activity(store, activity_id)
    else:
        show_activities(store)
except ValueError as exc:
    st.error(translate(str(exc)))
except APIError as exc:
    if exc.code in {"PGRST205", "42P01"}:
        st.info(translate("分帳功能正在等候資料庫初始化。"))
    elif exc.code == "42501":
        st.error(translate("分帳資料庫尚未開放伺服器存取。"))
    else:
        st.error(translate("分帳資料暫時無法讀取或儲存，請稍後再試。"))
