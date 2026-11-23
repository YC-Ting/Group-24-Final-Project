# NTHU Friends React 版

React 提供介面。Supabase Auth 提供 Google 登入，Supabase Postgres 沿用現有資料。Python HTTP 服務保留原本的分帳、揪團、課表及交通邏輯，並在伺服器驗證使用者和資料存取權限。

## 開發

使用 Python 3.12 和 Node.js 22。從儲存庫根目錄執行以下指令，兩個服務分別在不同終端機執行。

```sh
python -m pip install -r react_app/requirements.txt
python -m uvicorn react_app.server:app --reload
```

```sh
npm --prefix react_app install
npm --prefix react_app run dev
```

課程資料 `data/courses.json` 不會自動更新，需要時從儲存庫根目錄執行 `python -m services.update_course`。

本機 React 網址是 `http://localhost:5173`。正式環境從儲存庫根目錄執行 `docker build -f react_app/Dockerfile -t nthu-friends .`。容器預設使用 8000 埠，可用 `PORT` 覆寫。

## 從網站安裝

用 HTTPS 部署同一個 React 容器，並把正式網址加到 Supabase 的 Redirect URLs。安裝入口在登入頁和個人檔案頁。

- Android Chrome 與桌面的 Chrome 或 Edge 可以點「安裝 App」，也可從瀏覽器選單安裝。
- iPhone 和 iPad 用 Safari 開啟網站，點「分享」→「加入主畫面」→「加入」。如果有「以網頁 App 開啟」選項，請保持開啟。
- 登入、好友、地圖與即時通勤資料需要網路。安裝後若在離線狀態開啟 App，會看見重試頁面。

在本機測試安裝和離線頁面時，先執行 `npm --prefix react_app run build`，再開啟 Python 服務的 `http://localhost:8000`。瀏覽器只會在正式建置中註冊 service worker。

## Supabase 設定

- 伺服器環境變數包括 `SUPABASE_URL`、`SUPABASE_PUBLISHABLE_KEY` 和 `SUPABASE_SERVICE_ROLE_KEY`。後者接受 Supabase Secret key 或舊版 service-role key，僅存放在伺服器。
- Google Auth 維持同一個 Supabase 專案。啟用 Google provider，將 Supabase Google callback URL 加入 Google OAuth 用戶端，並把 React 網址加入 Supabase 的 Redirect URLs。
- 已驗證的 Google 電子郵件用來尋找原有 `profiles.email` 與課表。資料表 ID、分帳、好友與群組關係沿用原值。請先確認現有 migrations 已套用。
- 選填環境變數 `TDX_CLIENT_ID` 和 `TDX_CLIENT_SECRET` 供市區公車即時到站和 YouBike 備援使用。

正式切換前，以測試帳號確認 Google 回呼、既有帳號讀取，以及兩個帳號的好友、揪團與分帳互動。
