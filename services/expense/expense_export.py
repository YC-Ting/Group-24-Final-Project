"""CSV rendering for an authorized ledger's outstanding transfers."""

import csv
from functools import lru_cache
from io import StringIO
from pathlib import Path


MESSAGES = Path(__file__).resolve().parents[2] / "data" / "interface_messages.tsv"


@lru_cache(maxsize=1)
def transfer_headings():
    headings = {}
    with MESSAGES.open(encoding="utf-8", newline="") as messages:
        languages, *rows = (line.rstrip("\r\n").split("\t") for line in messages)
        for row in rows:
            if row[0] in {"付款人", "收款人"}:
                headings[row[0]] = dict(zip(languages, row))
    return headings


def safe_cell(value):
    if value.lstrip().startswith(("=", "+", "@", "-")):
        return "'" + value
    return value


def transfers_csv(transfers, people, language):
    headings = transfer_headings()
    payer = headings.get("付款人", {}).get(language) or "付款人"
    recipient = headings.get("收款人", {}).get(language) or "收款人"
    output = StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow((safe_cell(payer), safe_cell(recipient), "TWD"))
    for row in transfers:
        sender = people.get(row["sender"], {}).get("name") or "—"
        receiver = people.get(row["recipient"], {}).get("name") or "—"
        dollars, change = divmod(row["cents"], 100)
        writer.writerow((safe_cell(sender), safe_cell(receiver), f"{dollars}.{change:02d}"))
    return "\ufeff" + output.getvalue().removesuffix("\r\n")
