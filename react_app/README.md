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

課程資料 `data/courses.json` 不會自動更新，需要時從儲存庫根目錄執行 `python -m services.schedules.update_course`。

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
- 本機執行 `make` 時，後端也會從 `react_app/.env.local` 讀取前端的 Supabase URL 與 publishable key；`.streamlit/secrets.toml` 中以 `SUPABASE_KEY` 命名的 `sb_secret_` 金鑰可作為本機 server key。
- Google Auth 維持同一個 Supabase 專案。啟用 Google provider，將 Supabase Google callback URL 加入 Google OAuth 用戶端，並把 React 網址加入 Supabase 的 Redirect URLs。
- 已驗證的 Google 電子郵件用來尋找原有 `profiles.email` 與課表。資料表 ID、分帳、好友與群組關係沿用原值。請先確認現有 migrations 已套用。
- 選填環境變數 `TDX_CLIENT_ID` 和 `TDX_CLIENT_SECRET` 供市區公車即時到站和 YouBike 備援使用。

正式切換前，以測試帳號確認 Google 回呼、既有帳號讀取，以及兩個帳號的好友、揪團與分帳互動。

## 收據掃描、校園探索與行事曆同步

先在 Supabase 執行 `supabase/migrations/20261209_checkins_calendar_feed.sql`，建立 `building_visits` 與 `calendar_feeds` 兩張表。

**收據掃描（分帳 → 新增支出）**

- 「掃描發票 QR」：Android Chrome 用內建的 BarcodeDetector 即時掃描電子發票左右兩個 QR Code，送到 `/api/receipt-scan`，由 `services/einvoice.py` 依固定格式解析字軌、日期、含稅總額與品項。iPhone Safari 沒有 BarcodeDetector，所以不顯示這顆按鈕。
- 「拍照讀取收據」：照片在手機上縮到長邊 2000 px 後上傳，伺服器先用 OpenCV（`opencv-python-headless`）找 QR Code；找不到、而且有設定 `ANTHROPIC_API_KEY` 時，才交給 AI 讀取傳統收據。AI 模型可用 `RECEIPT_AI_MODEL` 覆寫。沒有設定金鑰時，只支援電子發票。
- 掃描結果只預填表單，使用者確認後才會儲存。

**校園探索（個人檔案頁）**

- 在地圖開啟「分享狀態」時，定位誤差 60 公尺內、位於有名稱的建築，就會自動打卡；每棟建築每天記一次。經驗值與徽章規則在 `services/achievements.py`。
- 去過的建築在地圖上會變成淡綠色。

**行事曆同步（行事曆 → 行程總覽 / 課表）**

- 「下載 .ics」：一次匯入這學期的課程（每週重複，略過 `TEACHING_TERMS` 的放假日）與自己的行程。
- 「建立自動同步連結」：產生 `/calendar/<祕密代碼>.ics` 訂閱網址，Apple 行事曆用 `webcal://` 訂閱，Google 日曆用網址新增。日曆 App 會自己定期重新讀取。可隨時重設代碼讓舊網址失效。
- 前後端分開部署、或後端在反向代理後面時，設定 `PUBLIC_API_URL`（例如 `https://nthu-friends.onrender.com`），訂閱網址才會指向正確的後端。Render 免費方案休眠時，Google 第一次讀取可能逾時，之後會再重試。
- 新學期開始前，記得在 `services/calendar_model.py` 的 `TEACHING_TERMS` 加上學期起訖與放假日。

## 使用者回饋改版（2026-12）

- **速度**：前端會快取讀過的資料，切換分頁時先顯示上次的內容再背景更新，登入後也會預先讀取各分頁資料；畫面最上方的細線表示正在等伺服器。後端把登入驗證（2 分鐘）與個人檔案（30 秒）暫存在記憶體，API 回應會壓縮。Render 免費方案休眠時第一次開啟仍要等一分鐘，請確認 GitHub Actions 變數 `BACKEND_URL` 已設定，讓 `keep-backend-awake.yml` 定時喚醒。
- **通勤**：`/transport-map.json` 提供簡化過的校園底圖、公車路線與站點（公開、可快取）。YouBike 依可借車數分綠／黃／紅並顯示更新時間；校園公車顯示路線圖、下一班與各站估計時間；區間車與對外公車改成路線示意。
- **地圖**：可搜尋建築、宿舍、公車站與 YouBike 站（`/campus-search.json`），點建築或搜尋結果會出現地點卡片，可用 Google 地圖從目前位置導航。沒開「分享狀態」也能按 ◎ 定位，位置只顯示在自己的地圖上。
- **好友**：建立名片時系統自動配發六位數字的好友 ID，不能自訂；改版前自訂的 ID 由 `supabase/migrations/20261222_numeric_friend_codes.sql` 一次換成六位數字（好友關係不變，舊 ID 失效並留存在 `friend_code_history`），請先執行再部署前端，因為輸入框在手機上只會跳出數字鍵盤；好友頁最上方顯示自己的 ID，可以複製或分享。在地圖上點好友的頭像會出現迷你個人檔案（系所、狀態、公開的課表）；分享狀態時好友走到 150 公尺內會提醒。打招呼功能已移除，資料庫的 `pokes` 表不再使用。
- **課表**：可以貼上校務資訊系統的選課結果或科號清單匯入；行程總覽可選擇一次看 1、3、5 或 7 天。
- **頭像**：大張照片會先在手機上縮小再裁切，不再卡住；原檔上限放寬到 30 MB。
