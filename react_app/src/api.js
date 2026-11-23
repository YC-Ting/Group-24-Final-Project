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
  const result = await response.json();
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
