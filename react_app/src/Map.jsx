import React, {useEffect, useRef, useState} from 'react';
import {API_BASE, query, request, withLiveBikes} from './api';
import {Avatar, Segmented} from './ui';
import {Icon} from './art';

const CAMPUS = {lat: 24.793, lon: 120.994};
const MODULE_PATH = API_BASE + '/campus-map.mjs';
const STYLES = ['校園柔和', '街道細節', '夜間'];
const DENSITIES = ['精簡', '完整', '關閉'];

// 好友卡片上的狀態：超過兩分鐘沒更新就顯示「多久前在這裡」
function personStatus(person, t) {
  const age = person.age || 0;
  if (age < 120) return t(person.activity || '在線');
  const minutes = Math.floor(age / 60);
  const ago = minutes < 60 ? t('{0} 分鐘前').replace('{0}', minutes)
    : minutes < 1440 ? t('{0} 小時前').replace('{0}', Math.floor(minutes / 60))
    : t('{0} 天前').replace('{0}', Math.floor(minutes / 1440));
  return t('{0}在這裡').replace('{0}', ago);
}

// 地圖一直掛在最底層；切到其他分頁時只隱藏地圖自己的頂列與面板，地圖不必重新載入。
export default function Map({token, t, messages, active}) {
  const ref = useRef(null);
  const runtime = useRef(null);
  const [map, setMap] = useState(null);
  const [online, setOnline] = useState(false);
  const [center, setCenter] = useState(CAMPUS);
  const [style, setStyle] = useState(STYLES[0]);
  const [density, setDensity] = useState(DENSITIES[0]);
  const [activity, setActivity] = useState('');
  const [friend, setFriend] = useState(null);
  const [settings, setSettings] = useState(false);
  const [error, setError] = useState('');
  const [renderer, setRenderer] = useState(null);
  const [checkIn, setCheckIn] = useState('');  // 剛打卡的建築，顯示幾秒後消失

  useEffect(() => {
    let alive = true;
    import(/* @vite-ignore */ MODULE_PATH).then(module => {
      if (alive) setRenderer(() => module.default);
    }).catch(() => {
      if (alive) setError('3D 地圖無法啟動 · 平面地圖');
    });
    const links = ['/app/static/maplibre-gl-6.19.0.css', '/app/static/campus-map.css?v=10'].map(href => {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = href;
      document.head.append(link);
      return link;
    });
    return () => {
      alive = false;
      runtime.current?.();
      links.forEach(link => link.remove());
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => request(query('map', {lang: t.language}), token, undefined, controller.signal)
      .then(async data => ({...data, bikes: await withLiveBikes(data.bikes)}))
      .then(setMap).catch(error => {if (!controller.signal.aborted) setError(error.message);});
    refresh();
    const timer = setInterval(refresh, 15_000);
    return () => {controller.abort(); clearInterval(timer);};
  }, [token, t.language]);

  useEffect(() => {
    if (!renderer || !ref.current) return;
    runtime.current = renderer({
      data: {...map, people: (map?.people || []).filter(person => online || !person.is_me),
        center, center_mode: center === CAMPUS ? 'campus' : 'device',
        visited: map?.visited || [], style, density, online, messages, bikes: map?.bikes || [], bus_trips: map?.bus_trips || [], bus_stops: map?.bus_stops || []},
      parentElement: ref.current,
      setTriggerValue: (_name, value) => {
        setFriend(value);
      },
    });
  }, [renderer, map, center, style, density, online, messages]);

  useEffect(() => {
    if (!online) return;
    let alive = true;
    let lastSent = 0;
    const id = navigator.geolocation.watchPosition(({coords}) => {
      if (!alive || Date.now() - lastSent < 5000) return;
      lastSent = Date.now();
      const {latitude: lat, longitude: lon, accuracy} = coords;
      if (lat > 24.774 && lat < 24.813 && lon > 120.967 && lon < 121.017) setCenter({lat, lon});
      request('presence', token, {online: true, lat, lon, accuracy, activity, mode: activity ? 'custom' : 'auto'})
        .then(result => {
          // 今天第一次走進這棟建築：提示一下，地圖上也立刻標成已探索
          const place = result?.checked_in;
          if (!alive || !place?.new) return;
          setCheckIn(place.building);
          setMap(current => current && {...current, visited: [...new Set([...(current.visited || []), place.building])]});
        })
        .catch(error => {if (alive) setError(error.message);});
    }, () => {if (alive) setError('目前無法取得位置，請再試一次');});
    return () => {
      alive = false;
      navigator.geolocation.clearWatch(id);
    };
  }, [online, token, activity]);

  function share(next) {
    if (next && !navigator.geolocation) {
      setError('目前無法取得位置，請再試一次');
      return;
    }
    setError('');
    setOnline(next);
    if (!next) request('presence', token, {online: false}).catch(error => setError(error.message));
  }

  useEffect(() => {
    if (!checkIn) return;
    const timer = setTimeout(() => setCheckIn(''), 6000);
    return () => clearTimeout(timer);
  }, [checkIn]);

  const people = (map?.people || []).filter(item => !item.is_me);
  const person = map?.people.find(item => item.id === friend);
  const mapLabel = t('清華大學校園平面地圖');
  const count = t('{0} 位好友在地圖上').replace('{0}', people.length);
  return <>
    <div className="map-screen">
      <img className="map-fallback" src="/app/static/campus-preview.webp" alt={mapLabel}/>
      <div ref={ref}><div className="campus-map-root">
        <div className="campus-map is-loading"/>
        <div className="campus-preview">
          <canvas role="img" aria-label={mapLabel}/>
          <div className="campus-preview-people"/>
          <div className="transport-preview-card" hidden/>
          <div className="campus-preview-status" role="status">{t('2D 校園地圖 · 3D 載入中')}</div>
          <a className="campus-preview-credit" href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a>
        </div>
        <div className="campus-location-control">
          <div className="campus-location-status" role="status" hidden/>
          <button className="campus-locate" type="button" aria-label={t('我的位置')}>◎</button>
        </div>
      </div></div>
    </div>
    {active && <>
      <p className="map-chip">{count}</p>
      {error && <p className="map-chip map-chip-error" role="status">{t(error)}</p>}
      {checkIn && !error && <p className="map-chip map-chip-checkin" role="status">
        {t('已在「{0}」打卡').replace('{0}', t(checkIn))}</p>}
      {person && <aside className="card person-card map-person">
        <Avatar person={person}/>
        <div className="person-text"><strong>{person.name}</strong><span>{personStatus(person, t)}</span></div>
        <button className="ghost icon-button" aria-label={t('關閉')} onClick={() => setFriend(null)}>
          <Icon name="close"/>
        </button>
      </aside>}
      {settings && <div className="card map-popover" role="dialog" aria-label={t('設定')}>
        {online && <label>{t('自訂狀態')}<input maxLength={30} value={activity}
          onChange={event => setActivity(event.target.value)}/></label>}
        <Segmented label={t('底圖樣式')} options={STYLES} value={style} onChange={setStyle} t={t}/>
        <Segmented label={t('建築名稱')} options={DENSITIES} value={density} onChange={setDensity}
          t={value => t(value === '關閉' ? '不顯示建築名稱' : value)}/>
      </div>}
      <button type="button" className="map-pill" aria-pressed={online} onClick={() => share(!online)}>
        <Icon name="wave" size={22}/><span>{t('分享狀態')}</span>
      </button>
      <button type="button" className="map-round" aria-label={t('設定')} aria-expanded={settings}
        onClick={() => setSettings(!settings)}><Icon name="map" size={24}/></button>
    </>}
  </>;
}
