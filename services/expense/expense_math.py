"""Integer-cent allocations and transfer minimization."""

from array import array
from collections import defaultdict
from dataclasses import dataclass
import re


MAX_AMOUNT_CENTS = 100_000_000
MAX_WEIGHT = 100
EXACT_LIMIT = 16


def parse_money(value: str) -> int:
    value = value.strip()
    if not re.fullmatch(r"(?:[0-9]{1,7}|[0-9]{1,3}(?:,[0-9]{3}){1,2})(?:\.[0-9]{1,2})?", value):
        raise ValueError("請輸入有效的金額，最多兩位小數。")
    whole, _, fraction = value.replace(",", "").partition(".")
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if not 0 < cents <= MAX_AMOUNT_CENTS:
        raise ValueError("金額須介於 NT$0.01 至 NT$1,000,000。")
    return cents


def allocate_shares(amount_cents: int, weights: dict[str, int]) -> dict[str, int]:
    if not 0 < amount_cents <= MAX_AMOUNT_CENTS:
        raise ValueError("分攤金額超出範圍。")
    if any(type(weight) is not int or not 0 <= weight <= MAX_WEIGHT for weight in weights.values()):
        raise ValueError(f"權重須為 0 到 {MAX_WEIGHT} 的整數。")
    total_weight = sum(weights.values())
    if not total_weight:
        raise ValueError("至少一位成員的權重必須大於 0。")
    shares = {}
    remainders = []
    for person, weight in sorted(weights.items()):
        shares[person], remainder = divmod(amount_cents * weight, total_weight)
        remainders.append((-remainder, person))
    for _, person in sorted(remainders)[: amount_cents - sum(shares.values())]:
        shares[person] += 1
    return shares


def calculate_balances(people, entries):
    balances = {person: 0 for person in people}
    for entry in entries:
        amount = entry["amount_cents"]
        balances[entry["payer_id"]] += amount
        for person, share in allocate_shares(amount, entry["weights"]).items():
            balances[person] -= share
    return balances


@dataclass(frozen=True)
class Transfer:
    sender: str
    recipient: str
    cents: int


@dataclass(frozen=True)
class Settlement:
    transfers: list[Transfer]
    is_minimum: bool


def _settle_group(members):
    debtors = sorted(((-amount, person) for person, amount in members if amount < 0), reverse=True)
    creditors = sorted(((amount, person) for person, amount in members if amount > 0), reverse=True)
    transfers = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        owed, sender = debtors[i]
        due, recipient = creditors[j]
        amount = min(owed, due)
        transfers.append(Transfer(sender, recipient, amount))
        if owed == amount:
            i += 1
        else:
            debtors[i] = (owed - amount, sender)
        if due == amount:
            j += 1
        else:
            creditors[j] = (due - amount, recipient)
    return transfers


def _zero_sum_groups(entries):
    """Maximize zero-sum prefixes along a chain of subsets, in O(n × 2ⁿ)."""
    size = 1 << len(entries)
    totals = array("q", [0]) * size
    groups = bytearray(size)
    choices = bytearray(size)
    for mask in range(1, size):
        first_bit = mask & -mask
        totals[mask] = totals[mask ^ first_bit] + entries[first_bit.bit_length() - 1][1]
        remaining, best, choice = mask, -1, 0
        while remaining:
            bit = remaining & -remaining
            if groups[mask ^ bit] > best:
                best = groups[mask ^ bit]
                choice = bit.bit_length() - 1
            remaining ^= bit
        groups[mask] = best + (totals[mask] == 0)
        choices[mask] = choice

    order = []
    mask = size - 1
    while mask:
        index = choices[mask]
        order.append(entries[index])
        mask ^= 1 << index
    current, total = [], 0
    for entry in reversed(order):
        current.append(entry)
        total += entry[1]
        if total == 0:
            yield current
            current = []


def minimize_transfers(balances: dict[str, int]) -> Settlement:
    if sum(balances.values()) != 0:
        raise ValueError("分帳餘額不平衡。")
    # Equal and opposite balances can always be paired in an optimal solution.
    creditors = defaultdict(list)
    remaining = []
    transfers = []
    for person, amount in sorted(balances.items(), reverse=True):
        if amount > 0:
            creditors[amount].append(person)
    for person, amount in sorted(balances.items()):
        if amount >= 0:
            continue
        if creditors[-amount]:
            transfers.append(Transfer(person, creditors[-amount].pop(), -amount))
        else:
            remaining.append((person, amount))
    remaining.extend((person, amount) for amount, people in creditors.items() for person in people)
    number_owing = sum(amount < 0 for _, amount in remaining)
    if remaining and min(number_owing, len(remaining) - number_owing) == 1:
        # Every person on the larger side of the balance needs at least one transfer.
        return Settlement(transfers + _settle_group(remaining), True)
    if len(remaining) > EXACT_LIMIT:
        return Settlement(transfers + _settle_group(remaining), False)
    for group in _zero_sum_groups(remaining):
        transfers.extend(_settle_group(group))
    return Settlement(transfers, True)
