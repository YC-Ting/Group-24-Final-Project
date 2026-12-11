"""讀取台灣電子發票證明聯上的 QR Code，整理成分帳表單可以直接帶入的欄位。

左邊的 QR Code 前 77 個字是固定格式（財政部「電子發票證明聯一維及二維條碼規格」）：

    位置 1-10   發票字軌號碼（2 個英文字母 + 8 個數字）
    位置 11-17  開立日期（民國年 3 碼 + 月日 4 碼）
    位置 18-21  隨機碼
    位置 22-29  銷售額（未稅，16 進位）
    位置 30-37  總計額（含稅，16 進位）
    位置 38-45  買方統一編號（一般消費者為 00000000）
    位置 46-53  賣方統一編號
    位置 54-77  加密驗證資訊

之後以冒號分隔：營業人自行使用區、這張 QR Code 記載的品項數、發票品項總數、中文編碼，
接著是「品名:數量:單價」重複。右邊的 QR Code 以 ** 開頭，只接著寫剩下的品項。
"""

import base64
import re
from dataclasses import dataclass, field
from datetime import date

LEFT = re.compile(r"([A-Z]{2}\d{8})(\d{3})(\d{2})(\d{2})(\d{4})([0-9A-Fa-f]{8})([0-9A-Fa-f]{8})(\d{8})(\d{8})")
FIXED_LENGTH = 77


@dataclass
class Invoice:
    number: str
    issued_on: date
    random_code: str
    sales_amount: int
    total_amount: int
    buyer_id: str
    seller_id: str
    items: list = field(default_factory=list)  # [(品名, 數量, 單價)]

    @property
    def display_number(self):
        return f"{self.number[:2]}-{self.number[2:]}"


def _decode_name(name, encoding):
    if encoding == "2":
        try:
            raw = base64.b64decode(name, validate=True)
        except ValueError:
            return name
        for codec in ("utf-8", "big5"):
            try:
                return raw.decode(codec)
            except UnicodeDecodeError:
                pass
    return name


def _items(fields, encoding):
    items = []
    for index in range(0, len(fields) - 2, 3):
        name = _decode_name(fields[index].strip(), encoding)
        if not name:
            continue
        try:
            quantity, price = float(fields[index + 1]), float(fields[index + 2])
        except ValueError:
            continue
        items.append((name, quantity, price))
    return items


def parse_left(text):
    """解析左邊的 QR Code；格式不符就回傳 None。"""
    text = text.strip()
    match = LEFT.match(text)
    if not match or len(text) < FIXED_LENGTH:
        return None
    number, year, month, day, random_code, sales, total, buyer, seller = match.groups()
    try:
        issued_on = date(int(year) + 1911, int(month), int(day))
    except ValueError:
        return None
    invoice = Invoice(number, issued_on, random_code, int(sales, 16), int(total, 16), buyer, seller)
    rest = text[FIXED_LENGTH:]
    if rest.startswith(":"):
        rest = rest[1:]
    fields = rest.split(":")
    # fields: [自行使用區, 本條碼品項數, 總品項數, 編碼, 品名, 數量, 單價, ...]
    if len(fields) >= 4:
        invoice.items = _items(fields[4:], fields[3].strip())
    return invoice


def parse_codes(codes):
    """一張發票通常有左右兩個 QR Code；掃到的順序不一定，找出左邊那張再接上右邊的品項。"""
    invoice = None
    continuation = []
    for code in codes:
        if not isinstance(code, str):
            continue
        code = code.strip()
        if code.startswith("**"):
            continuation.append(code[2:])
        elif invoice is None:
            invoice = parse_left(code)
    if invoice is None:
        return None
    encoding = None
    for code in (code for code in codes if isinstance(code, str) and not code.strip().startswith("**")):
        fields = code.strip()[FIXED_LENGTH:].lstrip(":").split(":")
        if len(fields) >= 4:
            encoding = fields[3].strip()
            break
    for extra in continuation:
        invoice.items.extend(_items(extra.lstrip(":").split(":"), encoding))
    return invoice


def expense_draft(invoice):
    """轉成分帳表單需要的資料；「等 N 項」「發票 AB-…」這類文字由前端依介面語言組合。"""
    return {"title": invoice.items[0][0][:50] if invoice.items else "", "item_count": len(invoice.items),
            "invoice": invoice.display_number, "amount": str(invoice.total_amount),
            "date": invoice.issued_on.isoformat(), "source": "qr"}
