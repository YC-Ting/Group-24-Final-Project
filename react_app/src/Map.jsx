import React, {useEffect, useRef, useState} from 'react';
import {API_BASE, request} from './api';

const CAMPUS = {lat: 24.793, lon: 120.994};
const MODULE_PATH = API_BASE + '/campus-map.mjs';

export default function Map({token, t, messages, profile}) {
  const ref = useRef(null);
  const runtime = useRef(null);
  const [map, setMap] = useState(null);
  const [online, setOnline] = useState(false);
  const [center, setCenter] = useState(CAMPUS);
  const [style, setStyle] = useState('校園柔和');
  const [density, setDensity] = useState('精簡');
  const [activity, setActivity] = useState('');
  const [friend, setFriend] = useState(null);
  const [error, setError] = useState('');
  const [renderer, setRenderer] = useState(null);

  useEffect(() => {
    let active = true;
    import(/* @vite-ignore */ MODULE_PATH).then(module => {
      if (active) setRenderer(() => module.default);
    }).catch(() => {
      if (active) setError('3D 地圖無法啟動 · 平面地圖');
    });
    const links = ['/app/static/maplibre-gl-6.19.0.css', '/app/static/campus-map.css'].map(href => {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = href;
      document.head.append(link);
      return link;
    });
    return () => {
      active = false;
      runtime.current?.();
      links.forEach(link => link.remove());
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => request('map', token, undefined, controller.signal)
      .then(setMap).catch(error => {if (!controller.signal.aborted) setError(error.message);});
    refresh();
    const timer = setInterval(refresh, 15_000);
    return () => {controller.abort(); clearInterval(timer);};
  }, [token]);

  useEffect(() => {
    if (!renderer || !ref.current) return;
    runtime.current = renderer({
      data: {...map, people: (map?.people || []).filter(person => online || !person.is_me),
        center, center_mode: center === CAMPUS ? 'campus' : 'device',
        style, density, online, messages, bikes: map?.bikes || [], bus_trips: map?.bus_trips || [], bus_stops: map?.bus_stops || []},
      parentElement: ref.current,
      compactAttribution: false,
      setTriggerValue: (_name, value) => setFriend(value),
    });
  }, [renderer, map, center, style, density, online, messages]);

  useEffect(() => {
    if (!online) return;
    let active = true;
    let lastSent = 0;
    const id = navigator.geolocation.watchPosition(({coords}) => {
      if (!active || Date.now() - lastSent < 5000) return;
      lastSent = Date.now();
      const {latitude: lat, longitude: lon, accuracy} = coords;
      if (lat > 24.774 && lat < 24.813 && lon > 120.967 && lon < 121.017) setCenter({lat, lon});
      request('presence', token, {online: true, lat, lon, accuracy, activity, mode: activity ? 'custom' : 'auto'})
        .catch(error => {if (active) setError(error.message);});
    }, () => {if (active) setError('目前無法取得位置，請再試一次');});
    return () => {
      active = false;
      navigator.geolocation.clearWatch(id);
    };
  }, [online, token, activity]);

  function share(event) {
    if (event.target.checked && !navigator.geolocation) {
      setError('目前無法取得位置，請再試一次');
      return;
    }
    setOnline(event.target.checked);
    if (!event.target.checked) request('presence', token, {online: false}).catch(error => setError(error.message));
  }

  const person = map?.people.find(item => item.id === friend);
  const mapLabel = t('清華大學校園平面地圖');
  return <div className="map-screen">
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
    <div className="map-hud">
      <div className="map-topbar"><strong>NTHU Friends</strong>
        <details className="map-settings">
          <summary><span className="icon" aria-hidden="true">settings</span><span className="map-settings-label">{t('設定')}</span></summary>
          <div className="map-settings-panel sheet">
            <label><input type="checkbox" checked={online} onChange={share}/> {t('分享狀態')}</label>
            {online && <label>{t('自訂狀態')}<input maxLength={30} value={activity} onChange={event => setActivity(event.target.value)}/></label>}
            <label>{t('底圖樣式')} <select value={style} onChange={event => setStyle(event.target.value)}>{['校園柔和','街道細節','夜間'].map(value => <option key={value} value={value}>{t(value)}</option>)}</select></label>
            <label>{t('建築名稱')} <select value={density} onChange={event => setDensity(event.target.value)}>{['精簡','完整','關閉'].map(value => <option key={value} value={value}>{t(value)}</option>)}</select></label>
            <a href="#transport">{t('通勤資訊')}</a>
          </div>
        </details>
      </div>
      <div className="map-legend">{t('{0} 位好友在地圖上').replace('{0}', map?.people.filter(item => !item.is_me).length || 0)}</div>
      {error && <span className="map-error" role="status">{t(error)}</span>}
    </div>
    {person && <aside className="map-friend sheet"><strong>{person.name}</strong><span>{person.activity}</span><button className="secondary" onClick={() => setFriend(null)}>{t('關閉')}</button></aside>}
  </div>;
}
