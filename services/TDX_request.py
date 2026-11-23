import requests

from pathlib import Path
import os
from threading import Lock
from time import monotonic

TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/TDXConnect"
    "/protocol/openid-connect/token"
)

def _credentials():
    if os.getenv("TDX_CLIENT_ID") and os.getenv("TDX_CLIENT_SECRET"):
        return os.environ["TDX_CLIENT_ID"], os.environ["TDX_CLIENT_SECRET"]
    """讀出 TDX 金鑰。

    優先用 Streamlit 的 st.secrets（雲端部署時金鑰放在平台後台，
    不是檔案裡），讀不到才退回本地檔案。
    """
    try:
        import streamlit as st
        return st.secrets["TDX_CLIENT_ID"], st.secrets["TDX_CLIENT_SECRET"]
    except Exception:
        pass

    import tomllib
    _SECRETS_FILE = Path(__file__).parent.parent / ".streamlit" / "secrets.toml"
    data = tomllib.loads(_SECRETS_FILE.read_text(encoding="utf-8"))
    return data["TDX_CLIENT_ID"], data["TDX_CLIENT_SECRET"]


def _get_token():
    """用金鑰換一張 Access Token。

    TDX 是兩段式認證：金鑰換 token，之後請求帶 token。
    token 有效 24 小時，所以呼叫端應該快取，不要每次都換。
    """
    client_id, client_secret = _credentials()
    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
        timeout=15,
    )
    r.raise_for_status()
    return r.json()


_token_lock = Lock()
_token = None
_expires = 0

def get_token():
    global _token, _expires
    with _token_lock:
        if _token is None or monotonic() >= _expires:
            response = _get_token()
            _token = response["access_token"]
            _expires = monotonic() + max(0, int(response.get("expires_in", 86400)) - 60)
        return _token
