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

## 翻譯維護

介面、地標與常見課名分別放在 `data/interface_messages.tsv`、`data/place_messages.tsv`、`data/course_messages.tsv`，前後端共用這三份字典。每列須有英文、緬甸語和印尼語，並保留原文中的 `{0}` 等參數。

英文課名與教師拼寫優先使用校方課程資料；緬甸語、印尼語沒有收錄的課名會使用校方英文名。自訂課名、行程名稱和未知教室保留原文。API 的 `lang` 只影響顯示欄位，編輯課程時仍使用原始名稱和教室，避免把譯文寫回個人課表。課程搜尋也支援已收錄的本地語課名。

館舍名稱與代碼參考[清大課務組館舍代碼](https://curricul.site.nthu.edu.tw/p/404-1208-50862.php?Lang=zh-tw)及既有校園資料；宿舍專名保留既有地圖的拉丁拼寫，設施用途則翻成各語言。新增字典時可執行 `python -m unittest tests.test_localization`，檢查缺漏、重複、參數、地圖標籤涵蓋率及課表 API 的一致性。`node --test tests/test_frontend_localization.mjs` 另會檢查前端字典、自己的 ID 與對方 ID 的區別，以及地圖切換語言時的快取更新。

本機 React 網址是 `http://localhost:5173`。正式環境從儲存庫根目錄執行 `docker build -f react_app/Dockerfile -t nthu-friends .`。容器預設使用 8000 埠，可用 `PORT` 覆寫。

## 前後端分開部署（建議）

Render 免費方案閒置約 15 分鐘會休眠，重新喚醒要一分鐘左右。把前端放到不會休眠的靜態主機，App 畫面就能立刻打開，只有資料要等後端醒來。

**前端：Cloudflare Pages（或 Netlify、Vercel、Render Static Site）**

- Root directory：`react_app`；Build command：`npm run build`；Output directory：`dist`。建置會讀取儲存庫根目錄的 `data/` 與 `static/`，請連結整個儲存庫。
- 建置環境變數：
  - `VITE_API_BASE`：後端網址，例如 `https://nthu-friends.onrender.com`（結尾不要加 `/`）。
  - `VITE_SUPABASE_URL`、`VITE_SUPABASE_PUBLISHABLE_KEY`：與後端相同的值。publishable key 本來就會送到瀏覽器，可以放在前端；不要放 service-role 或 secret key。
- 在 Supabase 的 Redirect URLs 加入前端網址。手機上已安裝的舊版 App 要從新網址重新「加入主畫面」。

**後端：Render Web Service**

- 沿用 `react_app/Dockerfile`。新增環境變數 `ALLOWED_ORIGINS`，填前端網址（多個以逗號分隔），否則瀏覽器會擋下跨網域請求。
- `/healthz` 可用來檢查服務，也給排程 ping 使用。`.github/workflows/keep-backend-awake.yml` 會每 10 分鐘 ping 一次；請在 GitHub 的 Actions Variables 設定 `BACKEND_URL` 啟用。

沒有設定 `VITE_*` 變數時，前端會和以前一樣向同一個網域的後端取得設定，所以單一 Docker 容器的部署方式仍然可用。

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
