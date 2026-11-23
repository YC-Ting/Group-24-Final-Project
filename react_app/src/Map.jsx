import React, {useEffect, useRef, useState} from 'react';
import {API_BASE, request} from './api';
import Sheet from './Sheet';
import {Avatar, Segmented} from './ui';
import {Doodle, Icon} from './art';

const CAMPUS = {lat: 24.793, lon: 120.994};
const MODULE_PATH = API_BASE + '/campus-map.mjs';
const STYLES = ['校園柔和', '街道細節', '夜間'];
const DENSITIES = ['精簡', '完整', '關閉'];

function greeting() {
  const hour = Number(new Intl.DateTimeFormat('en-GB', {hour: 'numeric', hourCycle: 'h23', timeZone: 'Asia/Taipei'}).format(new Date()));
  return hour < 11 ? '早安，{0}' : hour < 18 ? '午安，{0}' : '晚安，{0}';
}

// 地圖一直掛在最底層；切到其他分頁時只隱藏地圖自己的頂列與面板，地圖不必重新載入。
export default function Map({token, t, messages, active, name}) {
  const ref = useRef(null);
  const runtime = useRef(null);
  const [map, setMap] = useState(null);
  const [online, setOnline] = useState(false);
  const [center, setCenter] = useState(CAMPUS);
  const [style, setStyle] = useState(STYLES[0]);
  const [density, setDensity] = useState(DENSITIES[0]);
  const [activity, setActivity] = useState('');
  const [friend, setFriend] = useState(null);
  const [snap, setSnap] = useState('peek');
  const [settings, setSettings] = useState(false);
  const [error, setError] = useState('');
  const [renderer, setRenderer] = useState(null);

  useEffect(() => {
    let alive = true;
    import(/* @vite-ignore */ MODULE_PATH).then(module => {
      if (alive) setRenderer(() => module.default);
    }).catch(() => {
      if (alive) setError('3D 地圖無法啟動 · 平面地圖');
    });
    const links = ['/app/static/maplibre-gl-6.19.0.css', '/app/static/campus-map.css?v=3'].map(href => {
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
      setTriggerValue: (_name, value) => {
        setFriend(value);
        if (value) setSnap('half');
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
      <Sheet className="sheet-map" snap={snap} onSnap={setSnap} label={t('地圖')}
        header={<div className="sheet-title">
          <div><h1>{t(greeting()).replace('{0}', name || '')}</h1><p>{t('看見朋友在哪裡，也找到今天要去的地方')}</p></div>
          <Doodle name="map"/>
        </div>}>
        <div className="action-block">
          <button type="button" className="action-tile" aria-pressed={online} onClick={() => share(!online)}>
            <span className="tile-icon"><Icon name="wave" size={26}/></span>{t('分享狀態')}
          </button>
          <a className="action-tile" href="#transport">
            <span className="tile-icon"><Icon name="bus" size={26}/></span>{t('通勤資訊')}
          </a>
          <button type="button" className="action-tile" aria-pressed={settings} onClick={() => {
            setSettings(!settings);
            if (!settings) setSnap('full');
          }}>
            <span className="tile-icon"><Icon name="map" size={26}/></span>{t('設定')}
          </button>
        </div>
        <p className="banner">{count}</p>
        {error && <p className="notice" role="status">{t(error)}</p>}
        {online && <label className="card">{t('自訂狀態')}<input maxLength={30} value={activity}
          onChange={event => setActivity(event.target.value)}/></label>}
        {person && <div className="card person-card">
          <Avatar person={person}/>
          <div className="person-text"><strong>{person.name}</strong><span>{person.activity}</span></div>
          <button className="ghost icon-button" aria-label={t('關閉')} onClick={() => setFriend(null)}>
            <Icon name="close"/>
          </button>
        </div>}
        {people.length > 0 && <ul className="card people-list">{people.map(item => <li key={item.id}>
          <button type="button" className="list-button" aria-current={item.id === friend || undefined}
            onClick={() => {setFriend(item.id); setSnap('half');}}>
            <Avatar person={item}/>
            <span className="person-text"><strong>{item.name}</strong><span>{item.activity}</span></span>
          </button>
        </li>)}</ul>}
        {settings && <div className="card">
          <Segmented label={t('底圖樣式')} options={STYLES} value={style} onChange={setStyle} t={t}/>
          <Segmented label={t('建築名稱')} options={DENSITIES} value={density} onChange={setDensity} t={t}/>
        </div>}
      </Sheet>
    </>}
  </>;
}
