import requests

from pathlib import Path
import streamlit as st

TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/TDXConnect"
    "/protocol/openid-connect/token"
)

def _credentials():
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


@st.cache_data(ttl=86400)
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
    return r.json()["access_token"]


def get_token():
    return _get_token()
