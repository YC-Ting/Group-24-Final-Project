"""Calendar storage. The browser only receives events it owns or aggregate free time."""

import secrets
from datetime import timedelta

from services.schedules.calendar_model import bridge_class_breaks, class_blocks, common_free, event_blocks
from services.profile.campus_profiles import friend_connections


class CalendarStore:
    def __init__(self, db, actor_id):
        self.db = db
        self.actor_id = actor_id

    def _events(self, ids, week, private=False):
        fields = "event_date,start_minute,end_minute,recurrence,repeat_until"
        if private:
            fields += ",id,title"
        first = (week - timedelta(days=1)).isoformat()
        last = (week + timedelta(days=6)).isoformat()
        rows = []
        offset = 0
        while True:
            page = (self.db.table("calendar_events").select(fields).in_("profile_id", sorted(ids))
                    .lte("event_date", last)
                    .or_(f"and(recurrence.eq.once,event_date.gte.{first}),"
                         f"and(recurrence.neq.once,or(repeat_until.is.null,repeat_until.gte.{first}))")
                    .order("event_date").order("id").range(offset, offset + 499).execute().data)
            rows.extend(page)
            if len(page) < 500:
                return rows
            offset += len(page)

    def events(self, week):
        return self._events({self.actor_id}, week, private=True)

    def all_events(self):
        """自己的全部行程（匯出到手機行事曆用），不限週次。"""
        rows, offset = [], 0
        while True:
            page = (self.db.table("calendar_events")
                    .select("id,title,event_date,start_minute,end_minute,recurrence,repeat_until")
                    .eq("profile_id", self.actor_id).order("event_date").order("id")
                    .range(offset, offset + 499).execute().data)
            rows.extend(page)
            if len(page) < 500:
                return rows
            offset += len(page)

    # 訂閱網址用的祕密代碼：知道網址的人都能讀到這份行事曆，所以可以隨時換新、讓舊網址失效。
    def feed_token(self, create=True):
        rows = self.db.table("calendar_feeds").select("token").eq("profile_id", self.actor_id).execute().data
        if rows:
            return rows[0]["token"]
        return self.reset_feed_token() if create else None

    def reset_feed_token(self):
        token = secrets.token_urlsafe(24)
        self.db.table("calendar_feeds").upsert({"profile_id": self.actor_id, "token": token},
                                               on_conflict="profile_id").execute()
        return token

    @staticmethod
    def profile_for_token(db, token):
        if not isinstance(token, str) or not 20 <= len(token) <= 64:
            return None
        rows = db.table("calendar_feeds").select("profile_id").eq("token", token).limit(1).execute().data
        return rows[0]["profile_id"] if rows else None

    def add_event(self, fields):
        self.db.table("calendar_events").insert({**fields, "profile_id": self.actor_id}).execute()

    def update_event(self, event_id, fields):
        (self.db.table("calendar_events").update(fields)
         .eq("id", event_id).eq("profile_id", self.actor_id).execute())

    def delete_event(self, event_id):
        self.db.table("calendar_events").delete().eq("id", event_id).eq("profile_id", self.actor_id).execute()

    def groups(self):
        owned = self.db.table("calendar_groups").select("id,name,owner_id").eq("owner_id", self.actor_id).execute().data
        memberships = (self.db.table("calendar_group_members").select("status,calendar_groups(id,name,owner_id)")
                       .eq("profile_id", self.actor_id).in_("status", ["pending", "accepted"]).execute().data)
        joined, pending = list(owned), []
        for row in memberships:
            if group := row["calendar_groups"]:
                (joined if row["status"] == "accepted" else pending).append(group)
        return joined, pending

    def create_group(self, name):
        result = self.db.table("calendar_groups").insert({"owner_id": self.actor_id, "name": name}).execute()
        return result.data[0]["id"]

    def respond(self, group_id, accept):
        (self.db.table("calendar_group_members").update({"status": "accepted" if accept else "declined"})
         .eq("group_id", group_id).eq("profile_id", self.actor_id).eq("status", "pending").execute())

    def rename(self, group_id, name):
        """只有建立者能改群組名稱。"""
        group, _ = self._group(group_id)
        if group["owner_id"] != self.actor_id:
            raise ValueError("只有群組建立者可以修改名稱。")
        name = str(name).strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("群組名稱需為 1 到 60 字。")
        self.db.table("calendar_groups").update({"name": name}).eq("id", group_id).execute()

    def remove_member(self, group_id, profile_id):
        """建立者把成員（含尚未接受邀請的人）移出群組。"""
        group, members = self._group(group_id)
        if group["owner_id"] != self.actor_id:
            raise ValueError("只有群組建立者可以移除成員。")
        if profile_id == group["owner_id"] or not any(row["profile_id"] == profile_id for row in members):
            raise ValueError("找不到這位成員。")
        (self.db.table("calendar_group_members").delete()
         .eq("group_id", group_id).eq("profile_id", profile_id).execute())

    def delete_group(self, group_id):
        """建立者刪除整個揪團（成員一起刪）；其他成員只是退出。"""
        group, _ = self._group(group_id)
        if group["owner_id"] == self.actor_id:
            self.db.table("calendar_group_members").delete().eq("group_id", group_id).execute()
            self.db.table("calendar_groups").delete().eq("id", group_id).eq("owner_id", self.actor_id).execute()
        else:
            (self.db.table("calendar_group_members").update({"status": "declined"})
             .eq("group_id", group_id).eq("profile_id", self.actor_id).execute())

    def _group(self, group_id):
        groups = self.db.table("calendar_groups").select("id,name,owner_id").eq("id", group_id).execute().data
        if not groups:
            raise ValueError("你沒有這個群組的存取權限。")
        group = groups[0]
        members = (self.db.table("calendar_group_members").select("profile_id,status")
                   .eq("group_id", group_id).execute().data)
        if group["owner_id"] != self.actor_id and not any(
            row["profile_id"] == self.actor_id and row["status"] == "accepted" for row in members
        ):
            raise ValueError("你沒有這個群組的存取權限。")
        return group, members

    def invite_options(self, group_id):
        """任何成員都能邀請自己的好友。已送出、還沒接受的也列出來（pending=True），只是不能再勾選。"""
        group, members = self._group(group_id)
        friends, _, _ = friend_connections(self.db, self.actor_id)
        status = {row["profile_id"]: row["status"] for row in members}
        options = friends - {group["owner_id"]} - {key for key, value in status.items() if value == "accepted"}
        names = self.names(options)
        return {key: {"name": name, "pending": status.get(key) == "pending"} for key, name in names.items()}

    def names(self, ids):
        if not ids:
            return {}
        rows = self.db.table("profiles").select("id,name").in_("id", sorted(ids)).execute().data
        return {row["id"]: row["name"] for row in rows}

    def invite(self, group_id, ids):
        group, members = self._group(group_id)
        friends, _, _ = friend_connections(self.db, self.actor_id)
        ids = set(ids)
        if not ids or not ids <= friends:
            raise ValueError("請選擇要邀請的好友。")
        # 已經邀請過（例如前一次請求其實已送出）的好友直接略過，不當成錯誤
        new = ids - {row["profile_id"] for row in members} - {group["owner_id"]}
        # 之前婉拒過的好友可以再邀請一次
        declined = ids & {row["profile_id"] for row in members if row["status"] == "declined"}
        if declined:
            (self.db.table("calendar_group_members").update({"status": "pending"})
             .eq("group_id", group_id).in_("profile_id", sorted(declined)).execute())
        if new:
            rows = [{"group_id": group_id, "profile_id": profile_id} for profile_id in sorted(new)]
            (self.db.table("calendar_group_members")
             .upsert(rows, on_conflict="group_id,profile_id", ignore_duplicates=True).execute())

    def availability(self, group_id, week, base_courses, start, end):
        group, members = self._group(group_id)
        ids = {group["owner_id"]} | {row["profile_id"] for row in members if row["status"] == "accepted"}
        profiles = self.db.table("profiles").select("email").in_("id", sorted(ids)).execute().data
        emails = [row["email"] for row in profiles]
        schedules = (self.db.table("user_schedules").select("schedule,custom_courses")
                     .in_("email", emails).execute().data) if emails else []
        courses = []
        for row in schedules:
            custom = row["custom_courses"] if isinstance(row["custom_courses"], dict) else {}
            selected = row["schedule"] if isinstance(row["schedule"], list) else []
            courses.extend(custom.get(code, base_courses.get(code)) for code in selected if code in custom or code in base_courses)
        events = self._events(ids, week)
        availability = {}
        for offset in range(7):
            day = week + timedelta(days=offset)
            # 連堂（包含不同門課節數相連）從第一節開始到最後一節結束都算有課，中間的下課不算空檔
            classes = bridge_class_breaks(class_blocks(day, courses, lambda _: "", merge_consecutive=True))
            busy = [*classes, *event_blocks(day, events)]
            availability[day] = common_free(busy, start, end)
        pending = self.names({row["profile_id"] for row in members if row["status"] == "pending"})
        return availability, self.names(ids), pending
