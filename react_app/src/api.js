import {useEffect, useState} from 'react';

// 前端與後端分開部署時，VITE_API_BASE 指向後端網址；同一個網域時留空。
export const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');

// 進行中的請求數：畫面最上方的進度條用它判斷要不要顯示。
let pending = 0;
const pendingListeners = new Set();
function trackPending(delta) {
  pending += delta;
  for (const listener of pendingListeners) listener(pending > 0);
}

export function usePending() {
  const [busy, setBusy] = useState(pending > 0);
  useEffect(() => {
    pendingListeners.add(setBusy);
    return () => {pendingListeners.delete(setBusy);};
  }, []);
  return busy;
}

// Render 免費方案休眠後喚醒約需一分鐘，逾時要比這個長一點，才不會在喚醒途中放棄。
const REQUEST_TIMEOUT_MS = 90_000;
const WAKING_STATUSES = new Set([502, 503, 504]);

// quiet：背景更新（地圖每 15 秒、位置回報、預先讀取）不顯示進度條
export async function request(path, token, body, signal, {quiet = false} = {}) {
  const headers = token ? {Authorization: 'Bearer ' + token} : {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  // 自己的 controller 同時處理逾時與呼叫端的取消（例如離開地圖頁）。
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {timedOut = true; controller.abort();}, REQUEST_TIMEOUT_MS);
  const cancel = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', cancel, {once: true});
  if (!quiet) trackPending(1);
  try {
    let response;
    try {
      response = await fetch(API_BASE + '/api/' + path, {
        method: body === undefined ? 'GET' : 'POST',
        headers, signal: controller.signal, body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (error) {
      if (signal?.aborted) throw error;  // 呼叫端自己取消，維持 AbortError 讓它忽略
      if (timedOut) throw new Error('伺服器回應太久，請稍後再試。');
      // 後端休眠時常連不上或被瀏覽器擋下（CORS），看起來和斷網一樣
      throw new Error('無法連線到伺服器，可能正在啟動，請稍候再試。');
    }
    // 後端休眠或當機時，回來的可能是主機商的 HTML 錯誤頁，不能直接當 JSON 讀
    let result, parsed = true;
    try {result = await response.json();} catch {parsed = false;}
    if (!response.ok || !parsed) {
      if (result?.error) throw new Error(result.error);
      if (WAKING_STATUSES.has(response.status)) throw new Error('伺服器正在啟動，請稍候約一分鐘再試。');
      throw new Error('服務暫時無法使用。');
    }
    return result;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', cancel);
    if (!quiet) trackPending(-1);
  }
}

// 讀取結果的快取：切換分頁時先顯示上次的資料，同時在背景重新讀取（stale-while-revalidate），
// 畫面不必每次都從「載入中」開始。同一個網址同時只會送出一次請求。
const cache = new Map();     // key -> {data, at}
const inflight = new Map();  // key -> Promise
const MAX_ENTRIES = 80;
const cacheKey = (path, token) => token + '\n' + path;

function load(path, token, quiet = false) {
  const key = cacheKey(path, token);
  if (inflight.has(key)) return inflight.get(key);
  const promise = request(path, token, undefined, undefined, {quiet}).then(data => {
    cache.delete(key);
    cache.set(key, {data, at: Date.now()});
    if (cache.size > MAX_ENTRIES) cache.delete(cache.keys().next().value);
    return data;
  }).finally(() => inflight.delete(key));
  inflight.set(key, promise);
  return promise;
}

// 寫入資料後呼叫：之前送出、還沒回來的讀取可能是舊資料，不要再共用。
export function invalidate() {
  inflight.clear();
}

// 等目前送出的讀取都回來（下拉刷新用）；有失敗就回傳第一個錯誤。最多等 12 秒，不讓轉圈卡住。
export async function settled() {
  await new Promise(resolve => setTimeout(resolve, 50));  // 等元件送出新的讀取
  const results = await Promise.race([Promise.allSettled([...inflight.values()]),
    new Promise(resolve => setTimeout(resolve, 12_000, []))]);
  return results.find(result => result.status === 'rejected')?.reason || null;
}

// 登入後先在背景抓常用頁面的資料，第一次切過去時就不用等。
export function prefetch(paths, token) {
  if (!token) return;
  const run = () => paths.forEach(path => {
    if (!cache.has(cacheKey(path, token))) load(path, token, true).catch(() => {});
  });
  if ('requestIdleCallback' in window) requestIdleCallback(run, {timeout: 2500});
  else setTimeout(run, 800);
}

export function useData(path, token, revision = 0) {
  const key = path && token ? cacheKey(path, token) : '';
  const [result, setResult] = useState(() => (key && cache.has(key) ? {key, data: cache.get(key).data} : {}));
  useEffect(() => {
    if (!key) return;
    let alive = true;
    const cached = cache.get(key);
    if (cached) setResult(current => current.key === key && current.data === cached.data ? current : {key, data: cached.data});
    load(path, token, Boolean(cached))
      .then(data => {if (alive) setResult({key, data});})
      .catch(error => {if (alive) setResult(current => current.key === key && current.data !== undefined
        ? current : {key, error: error.message});});
    return () => {alive = false;};
  }, [key, revision]);
  return result.key === key ? result : {};
}

export function query(action, params) {
  return action + '?' + new URLSearchParams(params);
}

// YouBike 備援：後端在國外主機上抓不到 YouBike 官方資料時，改由手機直接向官方取得
// （官方 JSON 允許跨網域讀取）。結果快取一分鐘，地圖與通勤頁共用。
const YOUBIKE_FEED = 'https://apis.youbike.com.tw/json/station-yb2.json';
let youbikeCache = null;

function youbikeCounts() {
  if (youbikeCache && Date.now() - youbikeCache.at < 60_000) return youbikeCache.promise;
  const promise = fetch(YOUBIKE_FEED).then(response => {
    if (!response.ok) throw new Error('YouBike');
    return response.json();
  }).then(rows => Object.fromEntries(rows.filter(row => row.status === 1).map(row =>
    [String(row.station_no), {can_rent: row.available_spaces, can_return: row.empty_spaces, updated_at: row.time}])));
  youbikeCache = {at: Date.now(), promise};
  promise.catch(() => {youbikeCache = null;});
  return promise;
}

// 站點沒有即時數量時才去補，有的話原樣回傳。
export async function withLiveBikes(stations) {
  if (!stations?.length || stations.every(station => station.can_rent != null)) return stations;
  try {
    const counts = await youbikeCounts();
    return stations.map(station => station.can_rent == null ? {...station, ...counts[String(station.station_no)]} : station);
  } catch {
    return stations;
  }
}

export function useLiveBikes(stations) {
  const [filled, setFilled] = useState(null);
  useEffect(() => {
    let alive = true;
    setFilled(null);
    withLiveBikes(stations).then(result => {if (alive) setFilled(result);});
    return () => {alive = false;};
  }, [stations]);
  return filled || stations;
}
