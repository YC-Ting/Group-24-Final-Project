"""行事曆群組權限與課表儲存的測試；資料庫用 MagicMock 取代。"""

import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

from services.profile import user_store
from services.schedules.calendar_store import CalendarStore


def rows(data):
    return SimpleNamespace(data=data)


class UserStoreTests(unittest.TestCase):
    def query(self, db):
        return db.table.return_value.select.return_value.eq.return_value.execute

    def test_load_returns_saved_courses(self):
        db = MagicMock()
        self.query(db).return_value = rows([{"schedule": ["A", "B"], "custom_courses": {"X": {"course_name": "社團"}}}])
        self.assertEqual(user_store.load("me@example.com", db), (["A", "B"], {"X": {"course_name": "社團"}}))
        db.table.assert_called_with("user_schedules")
        db.table.return_value.select.return_value.eq.assert_called_with("email", "me@example.com")

    def test_load_ignores_malformed_columns(self):
        db = MagicMock()
        self.query(db).return_value = rows([{"schedule": None, "custom_courses": "oops"}])
        self.assertEqual(user_store.load("me@example.com", db), ([], {}))

    def test_load_without_a_row_is_empty(self):
        db = MagicMock()
        self.query(db).return_value = rows([])
        self.assertEqual(user_store.load("me@example.com", db), ([], {}))

    def test_save_upserts_with_a_timestamp(self):
        db = MagicMock()
        user_store.save("me@example.com", ["A"], {"X": {}}, db)
        saved = db.table.return_value.upsert.call_args.args[0]
        self.assertEqual((saved["email"], saved["schedule"], saved["custom_courses"]), ("me@example.com", ["A"], {"X": {}}))
        self.assertTrue(saved["updated_at"].endswith("+00:00"))


class CalendarGroupAccessTests(unittest.TestCase):
    def store(self, actor, group, members):
        db = MagicMock()
        groups, member_rows = MagicMock(), MagicMock()
        db.table.side_effect = {"calendar_groups": groups, "calendar_group_members": member_rows}.__getitem__
        groups.select.return_value.eq.return_value.execute.return_value = rows([group] if group else [])
        member_rows.select.return_value.eq.return_value.execute.return_value = rows(members)
        return CalendarStore(db, actor)

    def test_owner_and_accepted_members_can_open_the_group(self):
        group = {"id": "g", "name": "讀書會", "owner_id": "host"}
        members = [{"profile_id": "a", "status": "accepted"}, {"profile_id": "b", "status": "pending"}]
        self.assertEqual(self.store("host", group, members)._group("g"), (group, members))
        self.assertEqual(self.store("a", group, members)._group("g")[0], group)

    def test_pending_members_and_strangers_are_refused(self):
        group = {"id": "g", "name": "讀書會", "owner_id": "host"}
        members = [{"profile_id": "b", "status": "pending"}]
        for actor in ("b", "stranger"):
            with self.assertRaises(ValueError):
                self.store(actor, group, members)._group("g")

    def test_missing_group_is_refused(self):
        with self.assertRaises(ValueError):
            self.store("host", None, [])._group("g")

    def test_any_member_sees_invite_options_with_pending_friends_marked(self):
        from unittest.mock import patch
        group = {"id": "g", "name": "讀書會", "owner_id": "host"}
        members = [{"profile_id": "a", "status": "accepted"}, {"profile_id": "b", "status": "pending"}]
        store = self.store("a", group, members)
        store.names = lambda ids: {key: key.upper() for key in ids}
        with patch("services.schedules.calendar_store.friend_connections", return_value=({"host", "b", "c"}, set(), set())):
            options = store.invite_options("g")
        # 建立者與已加入的人不列；已邀請未接受的標記 pending
        self.assertEqual(options, {"b": {"name": "B", "pending": True}, "c": {"name": "C", "pending": False}})


class CalendarStoreWriteTests(unittest.TestCase):
    def test_events_are_always_written_for_the_signed_in_user(self):
        db = MagicMock()
        store = CalendarStore(db, "me")
        store.add_event({"title": "社課", "profile_id": "someone-else"})
        self.assertEqual(db.table.return_value.insert.call_args.args[0]["profile_id"], "me")

    def test_update_and_delete_are_scoped_to_the_owner(self):
        db = MagicMock()
        store = CalendarStore(db, "me")
        store.update_event(7, {"title": "改名"})
        db.table.return_value.update.return_value.eq.assert_called_with("id", 7)
        db.table.return_value.update.return_value.eq.return_value.eq.assert_called_with("profile_id", "me")
        store.delete_event(7)
        db.table.return_value.delete.return_value.eq.return_value.eq.assert_called_with("profile_id", "me")

    def test_respond_only_changes_pending_invitations(self):
        db = MagicMock()
        CalendarStore(db, "me").respond("g", accept=False)
        update = db.table.return_value.update
        self.assertEqual(update.call_args.args[0], {"status": "declined"})
        update.return_value.eq.return_value.eq.return_value.eq.assert_called_with("status", "pending")

    def test_create_group_returns_the_new_id(self):
        db = MagicMock()
        db.table.return_value.insert.return_value.execute.return_value = rows([{"id": "new-group"}])
        self.assertEqual(CalendarStore(db, "me").create_group("期末讀書"), "new-group")
        self.assertEqual(db.table.return_value.insert.call_args.args[0], {"owner_id": "me", "name": "期末讀書"})

    def test_groups_split_joined_and_pending(self):
        db = MagicMock()
        groups, members = MagicMock(), MagicMock()
        db.table.side_effect = {"calendar_groups": groups, "calendar_group_members": members}.__getitem__
        owned = {"id": "g1", "name": "我的群組", "owner_id": "me"}
        groups.select.return_value.eq.return_value.execute.return_value = rows([owned])
        members.select.return_value.eq.return_value.in_.return_value.execute.return_value = rows([
            {"status": "accepted", "calendar_groups": {"id": "g2", "name": "社團", "owner_id": "x"}},
            {"status": "pending", "calendar_groups": {"id": "g3", "name": "專題", "owner_id": "y"}},
            {"status": "accepted", "calendar_groups": None},
        ])
        joined, pending = CalendarStore(db, "me").groups()
        self.assertEqual([g["id"] for g in joined], ["g1", "g2"])
        self.assertEqual([g["id"] for g in pending], ["g3"])

    def test_event_query_pages_through_large_results(self):
        db = MagicMock()
        chain = (db.table.return_value.select.return_value.in_.return_value.lte.return_value
                 .or_.return_value.order.return_value.order.return_value.range)
        first = [{"id": i} for i in range(500)]
        chain.return_value.execute.side_effect = [rows(first), rows([{"id": 500}])]
        events = CalendarStore(db, "me").events(date(2026, 11, 23))
        self.assertEqual(len(events), 501)
        self.assertEqual([call.args for call in chain.call_args_list], [(0, 499), (500, 999)])
        fields = db.table.return_value.select.call_args.args[0]
        self.assertIn("title", fields)


class DeleteTests(unittest.TestCase):
    def calendar(self, actor, owner="host"):
        store = CalendarStore(MagicMock(), actor)
        store._group = MagicMock(return_value=({"id": "g", "owner_id": owner}, []))
        return store

    def test_owner_deletes_the_whole_group(self):
        store = self.calendar("host")
        store.delete_group("g")
        tables = [call.args[0] for call in store.db.table.call_args_list]
        self.assertEqual(tables, ["calendar_group_members", "calendar_groups"])
        store.db.table.return_value.delete.return_value.eq.return_value.eq.assert_called_with("owner_id", "host")

    def test_member_only_leaves(self):
        store = self.calendar("a")
        store.delete_group("g")
        store.db.table.return_value.delete.assert_not_called()
        self.assertEqual(store.db.table.return_value.update.call_args.args[0], {"status": "declined"})

    def test_owner_deletes_activity_and_everything_in_it(self):
        from services.expense.expense_store import ExpenseStore
        store = ExpenseStore(MagicMock(), "host")
        store._activity = MagicMock(return_value={"owner_id": "host"})
        store.delete_activity("event")
        store._activity.assert_called_once_with("event", require_owner=True)
        tables = [call.args[0] for call in store.db.table.call_args_list]
        self.assertEqual(tables, ["expense_entries", "expense_guests", "expense_members", "expense_activities"])

    def test_members_cannot_delete_an_activity(self):
        from services.expense.expense_store import ExpenseStore
        store = ExpenseStore(MagicMock(), "member")
        store._activity = MagicMock(side_effect=ValueError("你沒有這個活動的存取權限。"))
        with self.assertRaises(ValueError):
            store.delete_activity("event")
        store.db.table.assert_not_called()


class RenameAndRemoveTests(unittest.TestCase):
    def expense(self, actor="host", entries=(), guests=None, members=()):
        from services.expense.expense_store import ExpenseStore
        store = ExpenseStore(MagicMock(), actor)
        store._activity = MagicMock(return_value={"owner_id": "host"})
        store.guests = MagicMock(return_value=guests or {})
        store._memberships = MagicMock(return_value=list(members))
        (store.db.table.return_value.select.return_value.eq.return_value.is_.return_value
         .execute.return_value) = rows(list(entries))
        return store

    def test_member_with_expenses_cannot_be_removed(self):
        store = self.expense(entries=[{"payer_id": "host", "weights": {"host": 1, "b": 1}}],
                             members=[{"profile_id": "b", "status": "accepted"}])
        with self.assertRaises(ValueError):
            store.remove_member("event", "b")
        store.db.table.return_value.delete.assert_not_called()

    def test_unused_guest_and_member_are_removed(self):
        store = self.expense(guests={"g1": "阿明"}, members=[{"profile_id": "b", "status": "accepted"}])
        store.remove_member("event", "g1")
        store.remove_member("event", "b")
        tables = [call.args[0] for call in store.db.table.call_args_list if call.args[0] != "expense_entries"]
        self.assertEqual(tables, ["expense_guests", "expense_members"])

    def test_creator_cannot_be_removed_and_names_are_checked(self):
        store = self.expense()
        with self.assertRaises(ValueError):
            store.remove_member("event", "host")
        with self.assertRaises(ValueError):
            store.rename("event", "   ")
        store.rename("event", " 期末聚餐 ")
        store.db.table.return_value.update.assert_called_with({"name": "期末聚餐"})

    def test_only_group_creator_renames_or_removes(self):
        store = CalendarStore(MagicMock(), "a")
        store._group = MagicMock(return_value=({"id": "g", "owner_id": "host"}, [{"profile_id": "a", "status": "accepted"}]))
        with self.assertRaises(ValueError):
            store.rename("g", "新名字")
        with self.assertRaises(ValueError):
            store.remove_member("g", "a")
        owner = CalendarStore(MagicMock(), "host")
        owner._group = store._group
        owner.remove_member("g", "a")
        owner.db.table.return_value.delete.return_value.eq.return_value.eq.assert_called_with("profile_id", "a")


if __name__ == "__main__":
    unittest.main()
