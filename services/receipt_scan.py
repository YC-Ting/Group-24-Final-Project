"""收據照片：先找電子發票 QR Code，找不到時（傳統收據、手寫收據）再交給 AI 讀取。

QR Code 辨識使用 OpenCV（opencv-python-headless）。AI 讀取需要設定 ANTHROPIC_API_KEY；
沒有設定時只支援電子發票 QR Code。
AI 每次呼叫都要付費，所以每人每天、全站每天各有次數上限（只算真的呼叫 AI 的次數，QR Code 不限）。
"""

import base64
import json
import os
import re
import threading
from datetime import date, timedelta

import httpx

from services.einvoice import expense_draft, parse_codes

AI_URL = "https://api.anthropic.com/v1/messages"
AI_MODEL = os.environ.get("RECEIPT_AI_MODEL", "claude-haiku-5-5")
MAX_IMAGE_BYTES = 5_000_000
AI_DAILY_LIMIT = int(os.environ.get("RECEIPT_AI_DAILY_LIMIT", "20"))
AI_SITE_DAILY_LIMIT = int(os.environ.get("RECEIPT_AI_SITE_DAILY_LIMIT", "300"))
# 記在記憶體：(使用者, 日期) -> 次數。伺服器重啟會歸零，但單一主機上足以擋住重複送出造成的費用。
_ai_usage = {}
_ai_lock = threading.Lock()
AI_PROMPT = (
    "This is a photo of a shop receipt from Taiwan. Read it and reply with JSON only, no other text: "
    '{"title": short name of what was bought (in the receipt\'s language, at most 30 characters), '
    '"amount": total paid as a number in New Taiwan dollars, "date": purchase date as YYYY-MM-DD or null, '
    '"item_count": number of line items}. '
    'Taiwanese dates may use the ROC calendar (year + 1911). If this is not a receipt, reply {"error": "not a receipt"}.'
)


def qr_codes(image_bytes):
    """回傳照片裡所有讀得到的 QR Code 文字。沒有安裝 OpenCV 時回傳空清單。"""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return []
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("無法讀取這張照片，請使用 JPG、PNG 或 WebP。")
    detector = cv2.QRCodeDetector()
    found = []
    # 發票上的 QR Code 很小又很密，原尺寸讀不到時放大再試一次
    for scale in (1, 2):
        source = image if scale == 1 else cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        try:
            ok, texts, _, _ = detector.detectAndDecodeMulti(source)
        except cv2.error:
            ok, texts = False, ()
        found.extend(text for text in (texts if ok else ()) if text)
        if not found:
            text, _, _ = detector.detectAndDecode(source)
            if text:
                found.append(text)
        if parse_codes(found):
            break
    return list(dict.fromkeys(found))


def ai_enabled():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def claim_ai_use(user, today):
    """登記一次 AI 呼叫；超過每人或全站的每日上限就拒絕。"""
    with _ai_lock:
        for key in [key for key in _ai_usage if key[1] != today]:
            del _ai_usage[key]
        if _ai_usage.get((user, today), 0) >= AI_DAILY_LIMIT:
            raise ValueError("今天的 AI 收據辨識次數已用完，請手動輸入或明天再試。")
        if sum(_ai_usage.values()) >= AI_SITE_DAILY_LIMIT:
            raise ValueError("AI 收據辨識今天太多人使用，請手動輸入或明天再試。")
        _ai_usage[(user, today)] = _ai_usage.get((user, today), 0) + 1


def _media_type(image_bytes):
    if image_bytes.startswith(b"\x89PNG"):
        return "image/png"
    if image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


def clean_ai_result(result, today):
    """AI 的回答只當作建議值：檢查格式與範圍，不合理的欄位就留空讓使用者自己填。"""
    if not isinstance(result, dict) or result.get("error"):
        raise ValueError("看不出這是收據，請手動輸入。")
    try:
        amount = round(float(result.get("amount")), 2)
    except (TypeError, ValueError):
        amount = 0
    title = str(result.get("title") or "").strip()[:50]
    try:
        spent = date.fromisoformat(str(result.get("date")))
        if not today - timedelta(days=730) <= spent <= today + timedelta(days=1):
            spent = today
    except ValueError:
        spent = today
    try:
        count = max(0, int(result.get("item_count") or 0))
    except (TypeError, ValueError):
        count = 0
    return {"title": title, "item_count": count, "invoice": "", "date": spent.isoformat(),
            "amount": f"{amount:g}" if 0 < amount <= 1_000_000 else "", "source": "ai"}


def read_with_ai(image_bytes, today, client=None):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise ValueError("找不到電子發票 QR Code。這張收據請手動輸入。")
    payload = {
        "model": AI_MODEL, "max_tokens": 300,
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": _media_type(image_bytes),
                                         "data": base64.b64encode(image_bytes).decode("ascii")}},
            {"type": "text", "text": AI_PROMPT},
        ]}],
    }
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        response = (client or httpx).post(AI_URL, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        text = "".join(part.get("text", "") for part in response.json().get("content", []))
    except (httpx.HTTPError, ValueError) as exc:
        raise ValueError("AI 暫時無法讀取收據，請手動輸入。") from exc
    match = re.search(r"\{.*\}", text, re.S)
    try:
        result = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        result = None
    return clean_ai_result(result, today)


def scan(codes, image_bytes, today, user=""):
    """先用前端掃到的 QR Code 文字，其次是照片裡的 QR Code，最後才用 AI。"""
    invoice = parse_codes(codes or [])
    if invoice is None and image_bytes:
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ValueError("照片太大，請重新拍攝。")
        invoice = parse_codes(qr_codes(image_bytes))
        if invoice is None:
            if ai_enabled():
                claim_ai_use(user, today)
            return read_with_ai(image_bytes, today)
    if invoice is None:
        raise ValueError("這不是電子發票的 QR Code，請對準發票左邊的 QR Code。")
    return expense_draft(invoice)
