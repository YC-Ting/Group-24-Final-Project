import React, {useEffect, useMemo, useRef, useState} from 'react';
import {API_BASE, query, request, withLiveBikes} from './api';
import {Avatar, Segmented} from './ui';
import {Icon} from './art';

const CAMPUS = {lat: 24.793, lon: 120.994};
const MODULE_PATH = API_BASE + '/campus-map.mjs';
const STYLES = ['校園柔和', '街道細節', '夜間'];
const DENSITIES = ['精簡', '完整', '關閉'];
// 好友在這個距離內、而且位置是最近 5 分鐘內更新的，就提醒「就在附近」
const NEARBY_METERS = 150;
const NEARBY_FRESH_SECONDS = 300;
const KIND_LABELS = {building: '建築', dorm: '宿舍', library: '圖書館', bus: '校園公車站', bike: 'YouBike 站'};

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

function meters(a, b) {
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad * Math.cos((a.lat + b.lat) / 2 * rad);
  return Math.round(6_371_000 * Math.hypot(dLat, dLon));
}

// App 內導航：邊走邊重新規劃路線的條件，以及視為已抵達的距離
const REROUTE_METERS = 20;
const REROUTE_SECONDS = 8;
const ARRIVED_METERS = 25;

// 載入中的小貓：沿著圓圈追著自己的尾巴跑
export function CatLoader({t, label = '載入中'}) {
  return <div className="cat-loader" role="status" aria-live="polite">
    <svg viewBox="0 0 120 120" aria-hidden="true">
      <circle className="cat-track" cx="60" cy="60" r="38"/>
      <g className="cat-runner">
        <g transform="translate(60 19) scale(1.2)">
          <path className="cat-tail" d="M-15 1c-8 0-12-7-7-12"/>
          <ellipse className="cat-body" cx="-4" cy="2" rx="12" ry="7.5"/>
          <path className="cat-body" d="M4.5-8 5.5-16 10-10ZM11-10l5-6 .5 8.5Z"/>
          <circle className="cat-body" cx="10" cy="-4" r="7.5"/>
          <circle className="cat-eye" cx="8.3" cy="-4.6" r="1.3"/>
          <circle className="cat-eye" cx="12.8" cy="-4.6" r="1.3"/>
          <path className="cat-leg" d="M-12 8l-2 5M-5 9l0 5M3 8l2 5M8 7l2 4"/>
        </g>
      </g>
    </svg>
    <span>{t(label)}<span className="cat-dots" aria-hidden="true"><i>.</i><i>.</i><i>.</i></span></span>
  </div>;
}

let placesPromise;
function loadPlaces() {
  placesPromise ||= fetch(API_BASE + '/campus-search.json').then(response => {
    if (!response.ok) throw new Error('places');
    return response.json();
  }).catch(error => {placesPromise = null; throw error;});
  return placesPromise;
}

function PlaceSearch({t, onPick, onClose}) {
  const [places, setPlaces] = useState([]);
  const [text, setText] = useState('');
  const [failed, setFailed] = useState(false);
  const input = useRef(null);
  useEffect(() => {
    input.current?.focus();
    loadPlaces().then(setPlaces).catch(() => setFailed(true));
  }, []);
  // 中文原名、目前語言的譯名都能搜；比對開頭的排前面
  const results = useMemo(() => {
    const term = text.trim().toLowerCase();
    if (!term) return [];
    return places.map(place => {
      const shown = t(place.name);
      const names = [place.name, shown].map(name => name.toLowerCase());
      const score = names.some(name => name.startsWith(term)) ? 0 : names.some(name => name.includes(term)) ? 1 : -1;
      return {...place, shown, score};
    }).filter(place => place.score >= 0).sort((a, b) => a.score - b.score || a.shown.length - b.shown.length).slice(0, 8);
  }, [places, text, t]);
  return <div className="card map-search-panel" role="dialog" aria-label={t('搜尋地點')}>
    <div className="map-search-field">
      <Icon name="search" size={20}/>
      <input ref={input} type="search" value={text} onChange={event => setText(event.target.value)}
        placeholder={t('搜尋建築、宿舍、公車站…')} aria-label={t('搜尋地點')} enterKeyHint="search"
        onKeyDown={event => {
          if (event.key === 'Enter' && results[0]) onPick(results[0]);
          if (event.key === 'Escape') onClose();
        }}/>
      <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={onClose}><Icon name="close" size={20}/></button>
    </div>
    {failed && <p role="alert">{t('地點資料暫時無法載入，請稍後再試。')}</p>}
    {text.trim() && !results.length && !failed && <p role="status" className="map-search-empty">{t('找不到符合的地點')}</p>}
    {results.length > 0 && <ul className="map-search-results">{results.map(place => <li key={place.kind + place.name}>
      <button type="button" onClick={() => onPick(place)}>
        <Icon name={place.kind === 'bus' ? 'bus' : place.kind === 'bike' ? 'bike' : 'pin'} size={20}/>
        <span><strong>{place.shown}</strong>{place.shown !== place.name && <small>{place.name}</small>}</span>
        <small className="map-search-kind">{t(KIND_LABELS[place.kind] || '建築')}</small>
      </button>
    </li>)}</ul>}
  </div>;
}

// 地圖一直掛在最底層；切到其他分頁時只隱藏地圖自己的頂列與面板，地圖不必重新載入。
export default function Map({token, t, messages, active, act, setPing, me}) {
  const ref = useRef(null);
  const runtime = useRef(null);
  const [map, setMap] = useState(null);
  const [online, setOnline] = useState(false);
  const [center, setCenter] = useState(CAMPUS);
  const [style, setStyle] = useState(STYLES[0]);
  const [density, setDensity] = useState(DENSITIES[0]);
  const [activity, setActivity] = useState('');
  const [friend, setFriend] = useState(null);
  const [place, setPlace] = useState(null);       // 地點卡片：點建築或搜尋結果
  const [focus, setFocus] = useState(null);       // 搜尋結果，地圖會飛過去插針
  const [searching, setSearching] = useState(false);
  const [settings, setSettings] = useState(false);
  const [error, setError] = useState('');
  const [renderer, setRenderer] = useState(null);
  const [checkIn, setCheckIn] = useState('');  // 剛打卡的建築，顯示幾秒後消失
  const [poking, setPoking] = useState(false);
  const alerted = useRef(new Set());           // 這次開啟 App 已經提醒過「在附近」的好友
  const [ready, setReady] = useState(false);   // 3D 地圖畫好之前先蓋一張固定的 2D 地圖
  const [position, setPosition] = useState(null);  // 自己的位置：只在自己的地圖上顯示，分享狀態時才上傳
  const [route, setRoute] = useState(null);        // App 內導航中的路線
  const routeRequest = useRef({at: 0, from: null});
  const settingsRef = useRef({online, activity});
  settingsRef.current = {online, activity};

  useEffect(() => {
    let alive = true;
    import(/* @vite-ignore */ MODULE_PATH).then(module => {
      if (alive) setRenderer(() => module.default);
    }).catch(() => {
      if (alive) {setError('3D 地圖無法啟動 · 平面地圖'); setReady(true);}
    });
    // 3D 地圖第一次畫完時，地圖模組會拿掉 .is-loading；太久沒好（網路慢、裝置不支援）就改用可拖曳的 2D 地圖
    const giveUp = setTimeout(() => {if (alive) setReady(true);}, 25_000);
    const observer = new MutationObserver(() => {
      const container = ref.current?.querySelector('.campus-map');
      if (container && !container.classList.contains('is-loading')) setReady(true);
    });
    if (ref.current) observer.observe(ref.current, {subtree: true, attributes: true, attributeFilter: ['class']});
    const links = ['/app/static/maplibre-gl-6.19.0.css', '/app/static/campus-map.css?v=12'].map(href => {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = href;
      document.head.append(link);
      return link;
    });
    return () => {
      alive = false;
      clearTimeout(giveUp);
      observer.disconnect();
      runtime.current?.();
      links.forEach(link => link.remove());
    };
  }, []);


  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => request(query('map', {lang: t.language}), token, undefined, controller.signal, {quiet: true})
      .then(async data => ({...data, bikes: await withLiveBikes(data.bikes)}))
      .then(data => {
        setMap(data);
        setError(current => (current && !current.includes('位置') ? '' : current));
        // 好友打招呼：在任何分頁都會跳出提示
        for (const poke of data.pokes || []) {
          setPing({text: t('{0} 向你打招呼').replace('{0}', poke.name), sticky: true,
            action: {label: t('回個招呼'), run: () => act('poke', {id: poke.from}).then(ok =>
              ok && setPing({text: t('已向{0}打招呼').replace('{0}', poke.name)}))}});
          navigator.vibrate?.(80);
        }
      })
      .catch(error => {if (!controller.signal.aborted) setError(error.message);});
    refresh();
    const timer = setInterval(refresh, 15_000);
    return () => {controller.abort(); clearInterval(timer);};
  }, [token, t.language]);

  // 自己的頭像一直顯示；沒有分享狀態時，狀態後面加上「（未公開）」，位置也不會上傳
  const serverMe = online ? (map?.people || []).find(person => person.is_me) : null;
  const localMe = position && me && !serverMe ? {id: me.id || 'me', is_me: true, name: me.name || '', avatar: me.avatar || '',
    lat: position.lat, lon: position.lon, age: 0,
    activity: online ? t(activity || '在線') : t(activity || '在線') + '（' + t('未公開') + '）'} : null;
  const shownPeople = [...(map?.people || []).filter(person => !person.is_me || person === serverMe), ...(localMe ? [localMe] : [])];

  useEffect(() => {
    if (!renderer || !ref.current) return;
    runtime.current = renderer({
      data: {...map, people: shownPeople,
        center, center_mode: center === CAMPUS ? 'campus' : 'device', focus,
        route: route && {key: route.key, path: route.path},
        visited: map?.visited || [], style, density, online, messages, bikes: map?.bikes || [], bus_trips: map?.bus_trips || [], bus_stops: map?.bus_stops || []},
      parentElement: ref.current,
      setTriggerValue: (name, value) => {
        if (name === 'place') {
          setFriend(null);
          setPlace(value);
        } else {
          setPlace(null);
          setFriend(value);
        }
      },
    });
  }, [renderer, map, center, style, density, online, messages, focus, position, me, activity, route]);

  // 在 App 內導航：從目前位置沿著校園道路走到目的地（不跳到 Google 地圖）
  async function planRoute(target, from, key) {
    routeRequest.current = {at: Date.now(), from};
    try {
      const result = await request(query('route', {from_lat: from.lat, from_lon: from.lon, to_lat: target.lat, to_lon: target.lon}), token);
      setRoute(current => key && current?.key !== key ? current : {...result, target, key: key || Date.now()});
      return true;
    } catch (failure) {
      setError(failure.message);
      return false;
    }
  }

  async function navigate(target) {
    if (!position) {
      setError('開啟定位後才能在 App 內導航');
      return;
    }
    setFriend(null);
    setPlace(null);
    setFocus(null);
    setSearching(false);
    await planRoute({name: target.name, lat: target.lat, lon: target.lon}, position);
  }

  // 導航中：走離上次規劃的起點一段距離就重新規劃；走到目的地附近就結束
  useEffect(() => {
    if (!route || !position) return;
    if (meters(position, route.target) <= ARRIVED_METERS) {
      setPing({text: t('已抵達{0}').replace('{0}', t(route.target.name))});
      setRoute(null);
      return;
    }
    const {at, from} = routeRequest.current;
    if (from && meters(from, position) >= REROUTE_METERS && Date.now() - at >= REROUTE_SECONDS * 1000) {
      planRoute(route.target, position, route.key);
    }
  }, [position]);

  // 一打開就開始定位（會跳出權限詢問）；位置只用來在自己的地圖上畫頭像，
  // 要按「分享狀態」才會上傳給好友。
  useEffect(() => {
    if (!navigator.geolocation) return;
    let alive = true;
    let lastSent = 0;
    let centered = false;
    const id = navigator.geolocation.watchPosition(({coords}) => {
      if (!alive) return;
      const {latitude: lat, longitude: lon, accuracy} = coords;
      const onCampus = lat > 24.774 && lat < 24.813 && lon > 120.967 && lon < 121.017;
      setPosition(current => current && Math.abs(current.lat - lat) < 1e-6 && Math.abs(current.lon - lon) < 1e-6 ? current : {lat, lon, accuracy});
      if (onCampus && !centered) {centered = true; setCenter({lat, lon});}
      const {online: sharing, activity: status} = settingsRef.current;
      if (!sharing || Date.now() - lastSent < 5000) return;
      lastSent = Date.now();
      if (onCampus) setCenter({lat, lon});
      request('presence', token, {online: true, lat, lon, accuracy, activity: status, mode: status ? 'custom' : 'auto'}, undefined, {quiet: true})
        .then(result => {
          // 今天第一次走進這棟建築：提示一下，地圖上也立刻標成已探索
          const visit = result?.checked_in;
          if (!alive || !visit?.new) return;
          setCheckIn(visit.building);
          setMap(current => current && {...current, visited: [...new Set([...(current.visited || []), visit.building])]});
        })
        .catch(error => {if (alive) setError(error.message);});
    }, () => {if (alive && settingsRef.current.online) setError('目前無法取得位置，請再試一次');},
    {enableHighAccuracy: true, maximumAge: 10_000});
    return () => {
      alive = false;
      navigator.geolocation.clearWatch(id);
    };
  }, [token]);

  // 剛打開分享時立刻上傳一次，不必等下一次定位更新
  useEffect(() => {
    if (!online || !position) return;
    request('presence', token, {online: true, lat: position.lat, lon: position.lon, accuracy: position.accuracy,
      activity, mode: activity ? 'custom' : 'auto'}, undefined, {quiet: true}).catch(error => setError(error.message));
  }, [online, activity]);

  // 分享狀態時，好友走到附近就提醒一次（每位好友每次開啟 App 最多一次）
  useEffect(() => {
    if (!online || !position || !map?.people) return;
    for (const person of map.people) {
      if (person.is_me || (person.age || 0) > NEARBY_FRESH_SECONDS || alerted.current.has(person.id)) continue;
      const distance = meters(position, person);
      if (distance > NEARBY_METERS) continue;
      alerted.current.add(person.id);
      setPing({text: t('{0} 就在附近（約 {1} 公尺）').replace('{0}', person.name).replace('{1}', distance), sticky: true,
        action: {label: t('打招呼'), run: () => act('poke', {id: person.id}).then(ok =>
          ok && setPing({text: t('已向{0}打招呼').replace('{0}', person.name)}))}});
      navigator.vibrate?.([60, 40, 60]);
      break;
    }
  }, [online, position, map]);

  function share(next) {
    if (next && !navigator.geolocation) {
      setError('目前無法取得位置，請再試一次');
      return;
    }
    setError('');
    setOnline(next);
    if (!next) request('presence', token, {online: false}, undefined, {quiet: true}).catch(error => setError(error.message));
  }

  useEffect(() => {
    if (!checkIn) return;
    const timer = setTimeout(() => setCheckIn(''), 6000);
    return () => clearTimeout(timer);
  }, [checkIn]);

  async function poke(target) {
    setPoking(true);
    if (await act('poke', {id: target.id})) setPing({text: t('已向{0}打招呼').replace('{0}', target.name)});
    setPoking(false);
  }

  function pick(result) {
    setSearching(false);
    setFriend(null);
    setFocus({...result, key: result.name + Date.now()});
    setPlace({name: result.name, lon: result.lon, lat: result.lat, kind: result.kind});
  }

  function closePlace() {
    setPlace(null);
    setFocus(null);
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
          <button className="campus-locate" type="button" aria-label={t('我的位置')}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path className="locate-arrow" d="M12 3.2 18.6 19a.5.5 0 0 1-.7.6L12 16.4l-5.9 3.2a.5.5 0 0 1-.7-.6Z"/>
            </svg>
          </button>
        </div>
      </div></div>
      {!ready && <div className="map-loading">
        <img src="/app/static/campus-preview.webp" alt={mapLabel}/>
        <CatLoader t={t} label="地圖載入中"/>
      </div>}
    </div>
    {active && <>
      {ready && (searching ? <PlaceSearch t={t} onPick={pick} onClose={() => setSearching(false)}/> :
        <button type="button" className="map-search-button" onClick={() => {setSearching(true); setSettings(false);}}>
          <Icon name="search" size={20}/><span>{t('搜尋地點')}</span>
          <small className="map-search-count">{count}</small>
        </button>)}
      {!searching && error && <p className="map-chip map-chip-error" role="status">{t(error)}</p>}
      {!searching && checkIn && !error && <p className="map-chip map-chip-checkin" role="status">
        {t('已在「{0}」打卡').replace('{0}', t(checkIn))}</p>}
      {person && <aside className="card person-card map-person">
        <Avatar person={person}/>
        <div className="person-text"><strong>{person.name}</strong><span>{personStatus(person, t)}</span></div>
        <div className="map-card-actions">
          <button type="button" className="secondary" disabled={poking} onClick={() => poke(person)}>
            <Icon name="wave" size={18}/>{t('打招呼')}</button>
          <button type="button" onClick={() => navigate(person)}>{t('導航')}</button>
          <button className="ghost icon-button" aria-label={t('關閉')} onClick={() => setFriend(null)}>
            <Icon name="close"/>
          </button>
        </div>
      </aside>}
      {place && !person && <aside className="card map-person place-card" aria-label={t(place.name)}>
        <div className="place-head">
          <span className="place-icon" aria-hidden="true"><Icon name={place.kind === 'bus' ? 'bus' : place.kind === 'bike' ? 'bike' : 'pin'}/></span>
          <div className="person-text"><strong>{t(place.name)}</strong>
            <span>{place.people?.length ? t('{0} 位好友在這裡').replace('{0}', place.people.length)
              : map?.visited?.includes(place.name) ? t('你來過這裡') : t(KIND_LABELS[place.kind] || '建築')}</span></div>
          <button className="ghost icon-button" aria-label={t('關閉')} onClick={closePlace}><Icon name="close"/></button>
        </div>
        {place.people?.length > 0 && <ul className="place-people">{place.people.map(entry => <li key={entry.name}>
          <strong>{entry.name}</strong>{entry.activity && <span>{entry.activity}</span>}</li>)}</ul>}
        <button type="button" className="button-primary" onClick={() => navigate(place)}>
          <Icon name="pin" size={18}/>{t('從我的位置導航')}</button>
      </aside>}
      {route && !person && !place && <aside className="card map-person route-card" aria-label={t('導航')}>
        <div className="place-head">
          <span className="place-icon" aria-hidden="true"><Icon name="pin"/></span>
          <div className="person-text"><strong>{t('前往{0}').replace('{0}', t(route.target.name))}</strong>
            <span>{t('步行約 {0} 分鐘 · {1} 公尺').replace('{0}', route.minutes).replace('{1}', route.meters)}</span></div>
        </div>
        {route.far_from_road && <small className="route-note">{t('你目前離校園道路較遠，路線僅供參考。')}</small>}
        <button type="button" className="secondary" onClick={() => setRoute(null)}>{t('結束導航')}</button>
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
