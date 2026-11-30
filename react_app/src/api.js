import {useEffect, useState} from 'react';

// 前端與後端分開部署時，VITE_API_BASE 指向後端網址；同一個網域時留空。
export const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');

export async function request(path, token, body, signal) {
  const headers = token ? {Authorization: 'Bearer ' + token} : {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch(API_BASE + '/api/' + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers, signal, body: body === undefined ? undefined : JSON.stringify(body),
  });
  let result;
  try {
    result = await response.json();
  } catch {
    // 後端休眠、重啟或 proxy 失敗時回應可能是空的。別讓 JSON 解析錯誤直接顯示給使用者。
    throw new Error('服務暫時無法使用。');
  }
  if (!response.ok) throw new Error(result.error || '服務暫時無法使用。');
  return result;
}

export function useData(path, token, revision = 0) {
  const [result, setResult] = useState({});
  useEffect(() => {
    if (!path || !token) return;
    const tick = new AbortController();
    request(path, token, undefined, tick.signal)
      .then(data => {if (!tick.signal.aborted) setResult({path, token, data});})
      .catch(error => {if (!tick.signal.aborted) setResult({path, token, error: error.message});});
    return () => tick.abort();
  }, [path, revision, token]);
  return result.path === path && result.token === token ? result : {};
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
