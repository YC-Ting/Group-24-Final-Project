import csv
import unittest
from io import StringIO

from services.expense.expense_export import transfers_csv


class TransferExportTests(unittest.TestCase):
    def test_csv_uses_localized_headers_exact_cents_and_safe_names(self):
        transfers = [{"sender": "payer", "recipient": "recipient", "cents": 12001},
                     {"sender": "recipient", "recipient": "unknown", "cents": 7}]
        people = {"payer": {"name": " =1+1"}, "recipient": {"name": '小王, "阿明"'}}
        document = transfers_csv(transfers, people, "id")
        self.assertTrue(document.startswith("\ufeff"))
        self.assertIn("\r\n", document)
        rows = list(csv.reader(StringIO(document[1:])))
        self.assertEqual(rows, [
            ["Pembayar", "Penerima", "TWD"],
            ["' =1+1", '小王, "阿明"', "120.01"],
            ['小王, "阿明"', "—", "0.07"],
        ])
