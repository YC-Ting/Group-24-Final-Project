from collections import Counter
from datetime import date
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from services.expense.expense_math import allocate_shares, calculate_balances, minimize_transfers, parse_money
from services.expense.expense_store import ExpenseStore


class ExpenseMathTests(unittest.TestCase):
    def test_weighted_cents_and_zero_weight(self):
        amount = parse_money("1,242.05")
        self.assertEqual(amount, 124205)
        self.assertEqual(allocate_shares(amount, {"a": 2, "b": 0, "c": 1}),
                         {"a": 82803, "b": 0, "c": 41402})
        with self.assertRaises(ValueError):
            allocate_shares(amount, {"a": 0, "b": 0})
        for text in ("1.001", "0", "-100", "12,34", "NaN"):
            with self.assertRaises(ValueError):
                parse_money(text)

    def test_ledger_balances_exclude_new_members_on_old_entries(self):
        entries = [
            {"payer_id": "a", "amount_cents": 600, "weights": {"a": 2, "b": 1}},
            {"payer_id": "b", "amount_cents": 150, "weights": {"a": 1, "b": 0, "c": 2}},
        ]
        self.assertEqual(calculate_balances(["a", "b", "c"], entries), {"a": 150, "b": -50, "c": -100})

    def test_minimizes_beyond_greedy_matching(self):
        # Greedily matching the largest debt and credit takes six here.
        # {-2,-4,+6} and {-3,-12,+7,+8} can each settle separately.
        balances = dict(zip("ABCDEFG", (-2, -3, -4, -12, 6, 7, 8)))
        result = minimize_transfers(balances)
        self.assertTrue(result.is_minimum)
        self.assertEqual(len(result.transfers), 5)
        self.assert_settled(balances, result.transfers)

    def test_large_group_still_balances_and_marks_the_result_as_approximate(self):
        balances = {f"debtor{i}": -2 for i in range(17)} | {"creditor": 15, "creditor2": 19}
        result = minimize_transfers(balances)
        self.assertFalse(result.is_minimum)
        self.assert_settled(balances, result.transfers)

    def assert_settled(self, balances, transfers):
        applied = Counter(balances)
        for transfer in transfers:
            self.assertGreater(transfer.cents, 0)
            applied[transfer.sender] += transfer.cents
            applied[transfer.recipient] -= transfer.cents
        self.assertTrue(all(cents == 0 for cents in applied.values()))


class ExpenseStoreTests(unittest.TestCase):
    def test_pending_member_never_fetches_ledger_entries(self):
        db = MagicMock()
        activities, members = MagicMock(), MagicMock()
        db.table.side_effect = {"expense_activities": activities, "expense_members": members}.__getitem__
        activities.select.return_value.eq.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "event", "owner_id": "host"}])
        accepted = members.select.return_value.eq.return_value.eq.return_value.eq
        accepted.return_value.execute.return_value = SimpleNamespace(data=[])
        with self.assertRaises(ValueError):
            ExpenseStore(db, "pending").ledger("event")
        accepted.assert_called_once_with("status", "accepted")
        self.assertNotIn("expense_entries", [call.args[0] for call in db.table.call_args_list])

    def test_pending_member_cannot_be_included_in_a_weighted_expense(self):
        store = ExpenseStore(MagicMock(), "host")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[{"profile_id": "guest", "status": "pending"}]), \
             patch.object(store, "guests", return_value={}), \
             self.assertRaises(ValueError):
            store.save_entry("event", "聚餐", "host", 100, {"host": 2, "guest": 1}, date.today(), "")
        store.db.table.assert_not_called()

    def test_member_without_account_can_pay_and_share(self):
        store = ExpenseStore(MagicMock(), "host")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[]), \
             patch.object(store, "guests", return_value={"g1": "阿明"}):
            store.save_entry("event", "晚餐", "g1", 300, {"host": 1, "g1": 1}, date.today(), "")
        inserted = store.db.table.return_value.insert.call_args.args[0]
        self.assertEqual(inserted["payer_id"], "g1")

    def test_completed_transfer_settles_both_balances(self):
        store = ExpenseStore(MagicMock(), "host")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[{"profile_id": "b", "status": "accepted"}]), \
             patch.object(store, "guests", return_value={}):
            store.record_transfer("event", "b", "host", 150, date(2026, 11, 24))
        transfer = store.db.table.return_value.insert.call_args.args[0]
        self.assertEqual((transfer["kind"], transfer["payer_id"], transfer["weights"]), ("transfer", "b", {"host": 1}))
        # 餐費 300 由 host 付、兩人平分：b 欠 150；記下 b → host 的轉帳後兩邊都歸零。
        meal = {"payer_id": "host", "amount_cents": 300, "weights": {"host": 1, "b": 1}}
        self.assertEqual(calculate_balances(["host", "b"], [meal, transfer]), {"host": 0, "b": 0})

    def test_any_member_can_invite_and_existing_members_are_skipped(self):
        store = ExpenseStore(MagicMock(), "member")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[{"profile_id": "member", "status": "accepted"},
                                                              {"profile_id": "a", "status": "pending"}]), \
             patch("services.expense.expense_store.friend_connections", return_value=({"host", "a", "b"}, set(), set())):
            store.invite("event", ["host", "a", "b"])
        rows = store.db.table.return_value.upsert.call_args.args[0]
        self.assertEqual(rows, [{"activity_id": "event", "profile_id": "b"}])

    def test_invite_list_never_offers_the_activity_owner(self):
        store = ExpenseStore(MagicMock(), "member")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[{"profile_id": "member", "status": "accepted"}]), \
             patch("services.expense.expense_store.friend_connections", return_value=({"host", "b"}, set(), set())), \
             patch.object(store, "profiles", side_effect=lambda ids: {key: {} for key in ids}):
            self.assertEqual(set(store.invited_friends("event")), {"b"})

    def test_transfer_must_be_between_activity_members(self):
        store = ExpenseStore(MagicMock(), "host")
        with patch.object(store, "_activity", return_value={"owner_id": "host"}), \
             patch.object(store, "_memberships", return_value=[{"profile_id": "b", "status": "pending"}]), \
             patch.object(store, "guests", return_value={}), \
             self.assertRaises(ValueError):
            store.record_transfer("event", "b", "host", 150, date.today())
        store.db.table.return_value.insert.assert_not_called()


if __name__ == "__main__":
    unittest.main()
