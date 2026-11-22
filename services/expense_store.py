"""Server-side access to private activity ledgers."""

from datetime import date, datetime, timezone

from services.campus_profiles import friend_connections
from services.expense_math import allocate_shares


ACTIVITY_FIELDS = "id,name,owner_id,created_at"
ENTRY_FIELDS = "id,created_by,payer_id,title,amount_cents,weights,occurred_on,note,updated_at"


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
        self._activity(activity_id, require_owner=True)
        friends, _, _ = friend_connections(self.db, self.actor_id)
        invited = {row["profile_id"] for row in self._memberships(activity_id)}
        return self.profiles(friends - invited)

    def invite(self, activity_id, profile_ids):
        available = self.invited_friends(activity_id)
        profile_ids = set(profile_ids)
        if not profile_ids or not profile_ids <= available.keys():
            raise ValueError("請選擇尚未受邀的好友。")
        rows = [{"activity_id": activity_id, "profile_id": profile_id} for profile_id in sorted(profile_ids)]
        (self.db.table("expense_members")
         .upsert(rows, on_conflict="activity_id,profile_id", ignore_duplicates=True).execute())

    def save_entry(self, activity_id, title, payer_id, amount_cents, weights, occurred_on, note, previous=None):
        activity = self._activity(activity_id)
        accepted = {activity["owner_id"]} | {
            row["profile_id"] for row in self._memberships(activity_id) if row["status"] == "accepted"
        }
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
