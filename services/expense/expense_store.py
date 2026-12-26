"""Server-side access to private activity ledgers."""

from datetime import date, datetime, timezone

from services.profile.campus_profiles import friend_connections
from services.expense.expense_math import allocate_shares


ACTIVITY_FIELDS = "id,name,owner_id,created_at,archived_at"
ENTRY_FIELDS = "id,created_by,payer_id,title,amount_cents,weights,occurred_on,note,updated_at,kind"
MAX_GUESTS = 30


class ExpenseStore:
    def __init__(self, db, actor_id):
        self.db, self.actor_id = db, actor_id

    def activities(self):
        owned = self.db.table("expense_activities").select(ACTIVITY_FIELDS).eq("owner_id", self.actor_id).execute().data
        memberships = (self.db.table("expense_members")
                       .select(f"status,expense_activities({ACTIVITY_FIELDS})")
                       .eq("profile_id", self.actor_id).in_("status", ["pending", "accepted"]).execute().data)
        joined = owned + [row["expense_activities"] for row in memberships
                          if row["status"] == "accepted" and row["expense_activities"]]
        invited = [row["expense_activities"] for row in memberships
                   if row["status"] == "pending" and row["expense_activities"]]
        return sorted(joined, key=lambda row: row["created_at"], reverse=True), invited

    def profiles(self, ids):
        if not ids:
            return {}
        rows = self.db.table("profiles").select("id,name,friend_code").in_("id", sorted(ids)).execute().data
        return {row["id"]: row for row in rows}

    def create_activity(self, name):
        name = name.strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("活動名稱需為 1 到 60 字。")
        return self.db.table("expense_activities").insert({"owner_id": self.actor_id, "name": name}).execute().data[0]["id"]

    def respond(self, activity_id, accept):
        changed = (self.db.table("expense_members").update({"status": "accepted" if accept else "declined"})
                   .eq("activity_id", activity_id).eq("profile_id", self.actor_id)
                   .eq("status", "pending").execute().data)
        if not changed:
            raise ValueError("這份邀請已處理或不存在。")

    def _activity(self, activity_id, require_owner=False):
        activities = self.db.table("expense_activities").select(ACTIVITY_FIELDS).eq("id", activity_id).execute().data
        if activities and activities[0]["owner_id"] == self.actor_id:
            return activities[0]
        if activities and not require_owner:
            accepted = (self.db.table("expense_members").select("profile_id")
                        .eq("activity_id", activity_id).eq("profile_id", self.actor_id)
                        .eq("status", "accepted").execute().data)
            if accepted:
                return activities[0]
        raise ValueError("你沒有這個活動的存取權限。")

    def _memberships(self, activity_id):
        return self.db.table("expense_members").select("profile_id,status").eq("activity_id", activity_id).execute().data

    def guests(self, activity_id):
        """沒有帳號的成員：{guest_id: name}。"""
        rows = (self.db.table("expense_guests").select("id,name").eq("activity_id", activity_id)
                .order("created_at").execute().data)
        return {row["id"]: row["name"] for row in rows}

    def _participants(self, activity, activity_id):
        """可以付款、分攤與轉帳的人：擁有者、已接受邀請的成員與沒有帳號的成員。"""
        return ({activity["owner_id"]}
                | {row["profile_id"] for row in self._memberships(activity_id) if row["status"] == "accepted"}
                | self.guests(activity_id).keys())

    def add_guest(self, activity_id, name):
        self._activity(activity_id)
        name = name.strip()
        if not 1 <= len(name) <= 20:
            raise ValueError("成員名稱需為 1 到 20 字。")
        if len(self.guests(activity_id)) >= MAX_GUESTS:
            raise ValueError(f"每個活動最多 {MAX_GUESTS} 位沒有帳號的成員。")
        self.db.table("expense_guests").insert(
            {"activity_id": activity_id, "name": name, "created_by": self.actor_id}).execute()

    def record_transfer(self, activity_id, sender, recipient, amount_cents, occurred_on):
        """把一筆建議轉帳標記為完成：記成「匯款人替收款人付了這筆錢」，雙方餘額就會互相抵銷。"""
        activity = self._activity(activity_id)
        people = self._participants(activity, activity_id)
        if sender == recipient or sender not in people or recipient not in people:
            raise ValueError("匯款人與收款人都必須是活動成員。")
        allocate_shares(amount_cents, {recipient: 1})
        self.db.table("expense_entries").insert({
            "activity_id": activity_id, "created_by": self.actor_id, "kind": "transfer",
            "title": "轉帳", "payer_id": sender, "amount_cents": amount_cents,
            "weights": {recipient: 1}, "occurred_on": occurred_on.isoformat(), "note": "",
        }).execute()

    def rename(self, activity_id, name):
        """只有建立者能改活動名稱。"""
        self._activity(activity_id, require_owner=True)
        name = str(name).strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("活動名稱需為 1 到 60 字。")
        self.db.table("expense_activities").update({"name": name}).eq("id", activity_id).execute()

    def remove_member(self, activity_id, member_id):
        """建立者把成員（有帳號或沒帳號）移出活動。已經出現在支出或轉帳裡的人不能刪，帳才不會對不起來。"""
        activity = self._activity(activity_id, require_owner=True)
        if member_id == activity["owner_id"]:
            raise ValueError("不能移除活動的建立者。")
        entries = (self.db.table("expense_entries").select("payer_id,weights")
                   .eq("activity_id", activity_id).is_("voided_at", "null").execute().data)
        if any(entry["payer_id"] == member_id or (entry.get("weights") or {}).get(member_id) for entry in entries):
            raise ValueError("這位成員已經有支出或轉帳紀錄，請先刪除相關紀錄再移除。")
        if member_id in self.guests(activity_id):
            self.db.table("expense_guests").delete().eq("activity_id", activity_id).eq("id", member_id).execute()
        elif any(row["profile_id"] == member_id for row in self._memberships(activity_id)):
            self.db.table("expense_members").delete().eq("activity_id", activity_id).eq("profile_id", member_id).execute()
        else:
            raise ValueError("找不到這位成員。")

    def delete_activity(self, activity_id):
        """只有建立者能刪除活動；支出、轉帳、成員與無帳號成員一起刪掉。"""
        self._activity(activity_id, require_owner=True)
        for table in ("expense_entries", "expense_guests", "expense_members"):
            self.db.table(table).delete().eq("activity_id", activity_id).execute()
        self.db.table("expense_activities").delete().eq("id", activity_id).eq("owner_id", self.actor_id).execute()

    def set_archived(self, activity_id, archived):
        self._activity(activity_id)
        value = datetime.now(timezone.utc).isoformat() if archived else None
        self.db.table("expense_activities").update({"archived_at": value}).eq("id", activity_id).execute()

    def ledger(self, activity_id):
        activity = self._activity(activity_id)
        members = self._memberships(activity_id)
        entries = []
        offset = 0
        while True:
            page = (self.db.table("expense_entries").select(ENTRY_FIELDS)
                    .eq("activity_id", activity_id).is_("voided_at", "null")
                    .order("occurred_on", desc=True).order("created_at", desc=True).order("id")
                    .range(offset, offset + 199).execute().data)
            entries.extend(page)
            if len(page) < 200:
                break
            offset += len(page)
        return activity, members, entries

    def invited_friends(self, activity_id):
        """自己的好友中，還沒加入、也還沒受邀的人。活動的任何成員都可以邀請自己的好友。"""
        activity = self._activity(activity_id)
        friends, _, _ = friend_connections(self.db, self.actor_id)
        invited = {activity["owner_id"]} | {row["profile_id"] for row in self._memberships(activity_id)}
        return self.profiles(friends - invited)

    def invite(self, activity_id, profile_ids):
        activity = self._activity(activity_id)
        friends, _, _ = friend_connections(self.db, self.actor_id)
        profile_ids = set(profile_ids)
        if not profile_ids or not profile_ids <= friends:
            raise ValueError("請選擇要邀請的好友。")
        # 已經加入或受邀過的好友直接略過，不當成錯誤
        new = profile_ids - {activity["owner_id"]} - {row["profile_id"] for row in self._memberships(activity_id)}
        if new:
            rows = [{"activity_id": activity_id, "profile_id": profile_id} for profile_id in sorted(new)]
            (self.db.table("expense_members")
             .upsert(rows, on_conflict="activity_id,profile_id", ignore_duplicates=True).execute())

    def save_entry(self, activity_id, title, payer_id, amount_cents, weights, occurred_on, note, previous=None):
        activity = self._activity(activity_id)
        accepted = self._participants(activity, activity_id)
        if payer_id not in accepted or not weights.keys() <= accepted:
            raise ValueError("付款人和分攤成員都必須已加入活動。")
        title, note = title.strip(), note.strip()
        if not 1 <= len(title) <= 60 or len(note) > 300 or not isinstance(occurred_on, date):
            raise ValueError("請確認項目名稱、日期與備註的格式。")
        allocate_shares(amount_cents, weights)
        fields = {"title": title, "payer_id": payer_id, "amount_cents": amount_cents,
                  "weights": weights, "occurred_on": occurred_on.isoformat(), "note": note}
        if previous:
            self._update_entry(activity_id, previous, fields)
        else:
            self.db.table("expense_entries").insert({
                **fields, "activity_id": activity_id, "created_by": self.actor_id,
            }).execute()

    def void_entry(self, activity_id, previous):
        self._activity(activity_id)
        self._update_entry(activity_id, previous, {"voided_at": datetime.now(timezone.utc).isoformat()})

    def _update_entry(self, activity_id, previous, fields):
        changed = (self.db.table("expense_entries")
                   .update({**fields, "updated_at": datetime.now(timezone.utc).isoformat()})
                   .eq("id", previous["id"]).eq("activity_id", activity_id).eq("created_by", self.actor_id)
                   .eq("updated_at", previous["updated_at"]).is_("voided_at", "null").execute().data)
        if not changed:
            raise ValueError("無法變更這筆帳目。請重新整理，確認它仍是你建立且未作廢的帳目。")
