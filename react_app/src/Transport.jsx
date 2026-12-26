import React, {useEffect, useMemo, useRef, useState} from 'react';
import {API_BASE, useData, useLiveBikes} from './api';
import {Icon} from './art';
import {reducedMotion} from './motion';
import {Fold} from './ui';

// ── 示意地圖 ─────────────────────────────────────────────
// 校園底圖（邊界、道路、建築）由 /transport-map.json 提供，只抓一次、存在記憶體。
let geometryPromise;
function useGeometry() {
  const [geometry, setGeometry] = useState(null);
  useEffect(() => {
    geometryPromise ||= fetch(API_BASE + '/transport-map.json').then(response => {
      if (!response.ok) throw new Error('geometry');
      return response.json();
    }).catch(error => {geometryPromise = null; throw error;});
    let alive = true;
    geometryPromise.then(data => {if (alive) setGeometry(data);}).catch(() => {});
    return () => {alive = false;};
  }, []);
  return geometry;
}

const ORIGIN = {lon: 120.9922, lat: 24.7905};
const M_PER_LON = 111_320 * Math.cos(ORIGIN.lat * Math.PI / 180);
const M_PER_LAT = 110_540;
// 經緯度換成以公尺為單位的平面座標（y 往下），SVG 的 viewBox 就用公尺
const project = ([lon, lat]) => [(lon - ORIGIN.lon) * M_PER_LON, (ORIGIN.lat - lat) * M_PER_LAT];
const path = points => points.map((point, index) => {
  const [x, y] = project(point);
  return (index ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1);
}).join('');

function fitBox(points, padding, aspect = 1.15) {
  const xy = points.map(project);
  let [minX, minY, maxX, maxY] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [x, y] of xy) {
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minY = Math.min(minY, y); maxY = Math.max(maxY, y);
  }
  minX -= padding; maxX += padding; minY -= padding; maxY += padding;
  // 補成固定長寬比，地圖不會被壓扁
  const width = maxX - minX, height = maxY - minY;
  if (width / height < aspect) {
    const extra = height * aspect - width;
    minX -= extra / 2; maxX += extra / 2;
  } else {
    const extra = width / aspect - height;
    minY -= extra / 2; maxY += extra / 2;
  }
  return {x: minX, y: minY, width: maxX - minX, height: maxY - minY};
}

function CampusBase({geometry, box}) {
  return <g className="tmap-base" aria-hidden="true">
    <rect x={box.x} y={box.y} width={box.width} height={box.height} className="tmap-ground"/>
    {geometry.boundary.map((ring, index) => <path key={index} d={path(ring) + 'Z'} className="tmap-campus"/>)}
    {geometry.streets.map((line, index) => <path key={index} d={path(line)} className="tmap-street"/>)}
    {geometry.buildings.map((ring, index) => <path key={index} d={path(ring) + 'Z'} className="tmap-building"/>)}
  </g>;
}

function MapFrame({geometry, box, label, children}) {
  if (!geometry) return <div className="tmap tmap-loading" role="status"><span/></div>;
  return <svg className="tmap" viewBox={`${box.x} ${box.y} ${box.width} ${box.height}`} role="img" aria-label={label}
    style={{'--k': box.width / 340}}>
    <CampusBase geometry={geometry} box={box}/>
    {children}
  </svg>;
}

// 太靠左右邊緣的標籤改成往內對齊，避免被裁掉
function labelAnchor(x, box) {
  const ratio = (x - box.x) / box.width;
  return ratio < .14 ? 'start' : ratio > .86 ? 'end' : 'middle';
}

// 在地圖範圍外的點（例如南大校區）：貼在邊緣，畫一個指向它的箭頭
function clampToBox([x, y], box, inset) {
  const cx = Math.max(box.x + inset, Math.min(box.x + box.width - inset, x));
  const cy = Math.max(box.y + inset, Math.min(box.y + box.height - inset, y));
  return {x: cx, y: cy, outside: cx !== x || cy !== y, angle: Math.atan2(y - cy, x - cx) * 180 / Math.PI};
}

// ── YouBike ──────────────────────────────────────────────
function bikeLevel(station) {
  if (station.can_rent == null) return 'unknown';
  if (station.can_rent === 0) return 'empty';
  if (station.can_rent < 5) return 'low';
  return 'ok';
}
const LEVEL_TEXT = {ok: '車輛充足', low: '車輛不多', empty: '目前無車', unknown: '尚無即時資料'};

// 「清華大學(小吃部)」「NTHU (Snack Bar)」在小地圖上只顯示括號裡的部分
const shortStation = name => (/\(([^)]+)\)\s*$/.exec(name) || [, name])[1];

function clockOf(value) {
  if (!value) return '';
  const match = /(\d{1,2}):(\d{2})/.exec(String(value));
  return match ? match[1].padStart(2, '0') + ':' + match[2] : '';
}

function BikeView({stations, geometry, t}) {
  const [selected, setSelected] = useState('');
  const box = useMemo(() => fitBox(stations.filter(s => s.lng > 120.98).map(s => [s.lng, s.lat]), 190), [stations]);
  const k = box.width / 340;
  return <>
    <MapFrame geometry={geometry} box={box} label={t('YouBike 站點地圖')}>
      {stations.map(station => {
        const level = bikeLevel(station);
        const point = clampToBox(project([station.lng, station.lat]), box, 26 * k);
        const active = selected === station.station_no;
        return <g key={station.station_no} className={'tmap-bike is-' + level + (active ? ' is-active' : '')}
          transform={`translate(${point.x} ${point.y})`} role="button" tabIndex={0}
          aria-label={t(station.name) + ' · ' + t(LEVEL_TEXT[level])}
          onClick={() => setSelected(active ? '' : station.station_no)}
          onKeyDown={event => {if (event.key === 'Enter') setSelected(station.station_no);}}>
          {point.outside && <path className="tmap-offscreen" transform={`rotate(${point.angle}) scale(${k})`} d="M25 0 13 -9 13 9Z"/>}
          <circle r={(active ? 17 : 14) * k}/>
          <text className="tmap-count" dy={4.5 * k} style={{fontSize: 13 * k}}>{station.can_rent ?? '–'}</text>
          <text className="tmap-label" dy={(active ? 31 : 27) * k} style={{fontSize: 10.5 * k, textAnchor: labelAnchor(point.x, box)}}>
            {shortStation(t(station.name))}</text>
        </g>;
      })}
    </MapFrame>
    <ul className="station-list">{stations.map(station => {
      const level = bikeLevel(station);
      const total = station.total || (station.can_rent ?? 0) + (station.can_return ?? 0) || 1;
      return <li key={station.station_no} className={selected === station.station_no ? 'is-active' : undefined}>
        <button type="button" onClick={() => setSelected(selected === station.station_no ? '' : station.station_no)}>
          <span className={'station-badge is-' + level}>{station.can_rent ?? '–'}</span>
          <span className="station-main">
            <strong>{t(station.name)}</strong>
            {station.can_rent == null ? <small>{t('尚無即時資料')}</small> : <>
              <span className="capacity" aria-hidden="true"><span className={'is-' + level} style={{width: Math.min(100, 100 * station.can_rent / total) + '%'}}/></span>
              <small>{t('{0} 輛可借 · {1} 格可還').replace('{0}', station.can_rent).replace('{1}', station.can_return)}</small>
            </>}
          </span>
          {clockOf(station.updated_at) && <small className="station-time">{t('{0} 更新').replace('{0}', clockOf(station.updated_at))}</small>}
        </button>
      </li>;
    })}</ul>
    <ul className="legend" aria-label={t('圖例')}>
      {['ok', 'low', 'empty', 'unknown'].map(level => <li key={level}><span className={'legend-dot is-' + level}/>{t(LEVEL_TEXT[level])}</li>)}
    </ul>
  </>;
}

// ── 校園公車 ─────────────────────────────────────────────
const LINE_COLORS = {'紅線': 'red', '綠線': 'green'};
const pad = value => String(value).padStart(2, '0');
// 伺服器回傳的「9 分鐘後」是中文句子，改用分鐘數在前端組合，各語言都能翻譯
function waitText(minutes, t, soon = '即將發車') {
  if (minutes == null) return t('無班次資訊');
  if (minutes <= 0) return t(soon);
  if (minutes < 60) return t('{0} 分鐘後').replace('{0}', minutes);
  return t('{0} 小時 {1} 分後').replace('{0}', Math.floor(minutes / 60)).replace('{1}', minutes % 60);
}
function addMinutes(time, minutes) {
  const [h, m] = time.split(':').map(Number);
  const total = (h * 60 + m + minutes) % 1440;
  return pad(Math.floor(total / 60)) + ':' + pad(total % 60);
}

// 「時刻表」視窗：今天的完整班表，已經開走的變淡、下一班標出來
function TimetableDialog({title, subtitle, groups, t, onClose}) {
  const ref = useRef(null);
  useEffect(() => {ref.current.showModal();}, []);
  const close = () => {
    ref.current?.close();
    onClose();
  };
  return <dialog ref={ref} className="card timetable-dialog bus-timetable" aria-label={title} onClose={onClose}
    onClick={event => {if (event.target === ref.current) close();}}>
    <div className="dialog-head">
      <div><h2>{title}</h2>{subtitle && <small>{subtitle}</small>}</div>
      <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={close}><Icon name="close"/></button>
    </div>
    {groups.map(group => {
      const next = group.rows.find(row => !row.past);
      return <section key={group.label} className="timetable-group">
        {group.label && <h3>{group.label}</h3>}
        {group.rows.length ? <ol className="time-grid">{group.rows.map((row, index) => <li key={index}
          className={(row.past ? 'is-past' : '') + (row === next ? ' is-next' : '') + (row.tone ? ' line-' + row.tone : '')}>
          {row.time}</li>)}</ol> : <p role="status">{t('今天沒有班次')}</p>}
      </section>;
    })}
  </dialog>;
}

// 現在時間（台灣），用來把今天已經開走的班次標成灰色
function nowClock() {
  return new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Taipei', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}).format(new Date());
}

function CampusBusView({geometry, campus, timetable, t}) {
  const [showTable, setShowTable] = useState(false);
  const routes = geometry?.bus.routes || {};
  const lines = Object.keys(routes);
  const [line, setLine] = useState('');
  const active = lines.includes(line) ? line : lines[0];
  const route = routes[active];
  // 這條線接下來從起點發車的班次（「紅線/綠線」代表兩條同時發車）
  const departures = (campus?.[route?.stops[0]] || []).filter(row => !row.line || row.line.includes(active))
    .sort((a, b) => a.time.localeCompare(b.time)).filter((row, index, list) => index === 0 || row.time !== list[index - 1].time);
  const next = departures[0];
  const stops = geometry?.bus.stops || {};
  const box = useMemo(() => geometry ? fitBox(Object.values(geometry.bus.paths).flat(2), 120) : null, [geometry]);
  const k = box ? box.width / 340 : 1;
  return <>
    <div className="chips line-chips" role="group" aria-label={t('路線')}>
      {lines.map(name => <button type="button" key={name} aria-pressed={name === active} className={'line-' + LINE_COLORS[name]}
        onClick={() => setLine(name)}><span className="line-swatch"/>{t(name)}<small>{t(routes[name].direction)}</small></button>)}
    </div>
    {next ? <div key={active} className={'next-bus line-' + LINE_COLORS[active]}>
      <span className="next-bus-label">{t('下一班')}</span>
      <strong>{next.time}</strong>
      <span>{waitText(next.wait, t)}</span>
      {departures.length > 1 && <small>{t('之後')} {departures.slice(1, 4).map(row => row.time).join(' · ')}</small>}
    </div> : <p className="notice">{t('今天這條路線已經沒有班次了')}</p>}
    {box && <MapFrame geometry={geometry} box={box} label={t('校園公車路線圖')}>
      {Object.entries(geometry.bus.paths).map(([name, legs]) => <g key={name}
        className={'tmap-route line-' + LINE_COLORS[name] + (name === active ? ' is-active' : '')}>
        {legs.map((leg, index) => <path key={index} d={path(leg)}/>)}
      </g>)}
      {Object.entries(stops).map(([name, position]) => {
        const [x, y] = project(position);
        const order = route?.stops.indexOf(name);
        return <g key={name} className={'tmap-stop' + (order >= 0 ? ' is-on-route' : '')} transform={`translate(${x} ${y})`}>
          <circle r={7 * k}/>
          <text dy={-11 * k} style={{fontSize: 10.5 * k, textAnchor: labelAnchor(x, box)}}>{t(name)}</text>
        </g>;
      })}
    </MapFrame>}
    {showTable && route && <TimetableDialog t={t} onClose={() => setShowTable(false)}
      title={t('校園公車時刻表')} subtitle={t('{0} 發車 · 今天').replace('{0}', t(route.stops[0]))}
      groups={[{label: t(active), rows: (timetable?.[route.stops[0]] || [])
        .filter(row => !row.line || row.line.includes(active))
        .filter((row, index, list) => index === 0 || row.time !== list[index - 1].time)
        .map(row => ({...row, tone: LINE_COLORS[active]}))}]}/>}
    <div className="view-actions">
      <button type="button" className="secondary" onClick={() => setShowTable(true)}>
        <Icon name="calendar" size={18}/>{t('時刻表')}</button>
    </div>
    {route && <ol className={'route-strip line-' + LINE_COLORS[active]} aria-label={t('停靠站')}>
      {route.stops.map((name, index) => <li key={index} className={index === 0 || index === route.stops.length - 1 ? 'is-terminal' : undefined}>
        <span className="route-dot" aria-hidden="true"/>
        <span className="route-stop">{t(name)}</span>
        {next && <small>{index === 0 ? t('發車') + ' ' + next.time : t('約 {0}').replace('{0}', addMinutes(next.time, route.minutes[index]))}</small>}
      </li>)}
    </ol>}
    {next && <p className="hint">{t('除了發車時間，各站時間是依路線估計，實際會因路況提早或延後。')}</p>}
  </>;
}

// ── 南大區間車 ───────────────────────────────────────────
const SHUTTLE_TONES = ['teal', 'plum'];

function insideBox([x, y], box) {
  return x >= box.x && x <= box.x + box.width && y >= box.y && y <= box.y + box.height;
}

// 範圍外的站：沿著路線從那一站往回找，第一個進到地圖裡的點就是路線離開地圖的位置
function exitPoint(stop, box) {
  if (insideBox(project(stop.position), box)) return stop.position;
  const points = stop.route.path;
  const fromStart = stop.route.stops[0]?.name === stop.name;
  const ordered = fromStart ? points : [...points].reverse();
  const index = ordered.findIndex(point => insideBox(project(point), box));
  return index > 0 ? ordered[index - 1] : stop.position;
}

// 南大區間車路線圖：校本部內沿著道路畫出兩條路線，南大校區在地圖範圍外，畫在邊緣加上箭頭
function ShuttleMap({geometry, maps, t}) {
  const routes = Object.entries(maps || {});
  const box = useMemo(() => {
    const points = routes.flatMap(([, route]) => route.stops.filter(stop => stop.name !== '南大校區').map(stop => stop.position));
    return points.length ? fitBox(points, 150) : null;
  }, [maps]);
  if (!box || !routes.length) return null;
  const k = box.width / 340;
  const placed = new Set();
  return <MapFrame geometry={geometry} box={box} label={t('南大區間車路線圖')}>
    {routes.map(([name, route], index) => <path key={name} d={path(route.path)}
      className={'tmap-shuttle tone-' + SHUTTLE_TONES[index % 2]} style={{strokeWidth: (index ? 4 : 6) * k}}/>)}
    {routes.flatMap(([, route]) => route.stops.map(stop => ({...stop, route})))
      .filter(stop => !placed.has(stop.name) && placed.add(stop.name)).map(stop => {
      // 地圖範圍外的站（南大校區）：放在路線離開地圖的地方，箭頭指向它的方向
      const point = clampToBox(project(exitPoint(stop, box)), box, 30 * k);
      return <g key={stop.name} className={'tmap-stop is-on-route' + (point.outside ? ' is-far' : '')}
        transform={`translate(${point.x} ${point.y})`}>
        {point.outside && <path className="tmap-offscreen" transform={`rotate(${point.angle}) scale(${k})`} d="M25 0 13 -9 13 9Z"/>}
        <circle r={7 * k}/>
        <text dy={-11 * k} style={{fontSize: 10.5 * k, textAnchor: labelAnchor(point.x, box)}}>
          {t(stop.name)}</text>
      </g>;
    })}
  </MapFrame>;
}

function ShuttleView({geometry, shuttle, t}) {
  const directions = Object.keys(geometry?.shuttle || shuttle || {});
  const [direction, setDirection] = useState('');
  const active = directions.includes(direction) ? direction : directions[0];
  const info = geometry?.shuttle?.[active];
  const rows = shuttle?.[active] || [];
  const routeNames = Object.keys(info?.routes || {});
  return <>
    <div className="chips" role="group" aria-label={t('方向')}>
      {directions.map(name => <button type="button" key={name} aria-pressed={name === active} onClick={() => setDirection(name)}>{t(name)}</button>)}
    </div>
    <ul className="departures" key={active}>{rows.length ? rows.map((row, index) => <li key={index}>
      <strong className="departure-time">{row.time}</strong>
      <span>{t(row.route)}{row.paid && <small className="tag">{t('付費')}</small>}</span>
      <small>{waitText(row.wait, t)}</small>
    </li>) : <li className="empty">{t('目前沒有班次資訊')}</li>}</ul>
    <ShuttleMap geometry={geometry} maps={geometry?.shuttle_maps?.[active]} t={t}/>
    {routeNames.length > 1 && <ul className="legend" aria-label={t('圖例')}>
      {routeNames.map((name, index) => <li key={name}><span className={'legend-line tone-' + SHUTTLE_TONES[index % 2]}/>{t(name)}</li>)}
    </ul>}
    {info && <div className="shuttle-routes" key={active + '-routes'}>{Object.entries(info.routes).map(([name, description]) => {
      const stops = description.split('→').map(part => part.trim()).filter(Boolean);
      return <div key={name} className={'shuttle-route tone-' + SHUTTLE_TONES[routeNames.indexOf(name) % 2]}>
        <span className="shuttle-name">{t(name)}</span>
        <ol className="route-strip compact">{stops.map((stop, index) => <li key={index}
          className={index === 0 || index === stops.length - 1 ? 'is-terminal' : undefined}>
          <span className="route-dot" aria-hidden="true"/><span className="route-stop">{t(stop)}</span></li>)}</ol>
      </div>;
    })}</div>}
    {geometry?.shuttle_note && <p className="hint">{t(geometry.shuttle_note)}</p>}
  </>;
}

// ── 對外公車 ─────────────────────────────────────────────
function waitLevel(row) {
  if (row.minutes == null) return 'unknown';
  if (row.minutes <= 3) return 'now';
  if (row.minutes <= 12) return 'soon';
  return 'later';
}

// 沒有即時到站時：顯示時刻表上的下一班；今天已經沒有車就寫「末班已走」
function cityStatus(row, t) {
  if (row.minutes != null) return waitText(row.minutes, t, '即將進站');
  if (row.next_time) return t('下一班 {0}').replace('{0}', row.next_time);
  if (row.last_gone) return t('末班已走');
  return t(row.text || '無班次資訊');
}

// 建議在哪一站下車；去巨城要在東門市場轉乘綠線
function CityGuide({guide, t}) {
  if (!guide?.routes?.length) return null;
  const stops = [...new Set(guide.routes.map(route => route.alight))];
  return <Fold className="city-guide" title={t('建議下車')} summary={stops.map(stop => t(stop)).join(' / ')}>
    <ul>{stops.map(stop => <li key={stop}>
      <strong>{t(stop)}</strong>
      <small>{guide.routes.filter(route => route.alight === stop).map(route =>
        t('{0} 約 {1} 分鐘').replace('{0}', t(route.route)).replace('{1}', route.minutes)).join(' · ')}</small>
    </li>)}</ul>
    {guide.transfer && <div className="city-transfer">
      <span className="route-badge">{t(guide.transfer.route)}</span>
      <span>{t('在「{0}」轉乘{1}，坐到「{2}」約 {3} 分鐘').replace('{0}', t(guide.transfer.from))
        .replace('{1}', t(guide.transfer.route)).replace('{2}', t(guide.transfer.to)).replace('{3}', guide.transfer.minutes)}
        {guide.transfer.next?.length > 0 && <small>{t('{0} 接下來：{1}').replace('{0}', t(guide.transfer.route))
          .replace('{1}', guide.transfer.next.join(' · '))}</small>}</span>
    </div>}
    {guide.note && <small className="city-guide-note">{t(guide.note)}</small>}
  </Fold>;
}

function CityBusView({city, guides, timetables, t}) {
  const [table, setTable] = useState('');
  const groups = Object.entries(city || {});
  if (!groups.length) return <p role="status">{t('目前沒有班次資訊')}</p>;
  const now = nowClock();
  return <div className="city-groups">{groups.map(([destination, rows]) => <section key={destination} className="city-group">
    <div className="city-head">
      <span className="city-stop"><Icon name="bus" size={18}/>{t('清華大學')}</span>
      <span className="city-arrow" aria-hidden="true"/>
      <strong>{t(destination)}</strong>
      <button type="button" className="ghost city-table-button" onClick={() => setTable(destination)}>
        <Icon name="calendar" size={16}/>{t('時刻表')}</button>
    </div>
    <ul className="departures">{rows.length ? rows.map(row => <li key={row.route}
      className={'is-' + (row.minutes == null ? (row.next_time ? 'scheduled' : 'unknown') : waitLevel(row))}>
      <span className="route-badge">{t(row.route)}</span>
      <span className="wait-bar" aria-hidden="true"><span style={{width: row.minutes == null ? 0 : Math.max(6, 100 - row.minutes * 3) + '%'}}/></span>
      <small>{cityStatus(row, t)}{row.is_last && <span className="tag">{t('末班')}</span>}</small>
    </li>) : <li className="empty">{t('目前沒有班次資訊')}</li>}</ul>
    <CityGuide guide={guides?.[destination]} t={t}/>
    {table === destination && <TimetableDialog t={t} onClose={() => setTable('')}
      title={t('{0} 時刻表').replace('{0}', t(destination))}
      subtitle={t('清華大學站預計到站時間 · 今天')}
      groups={(timetables?.[destination] || []).map(entry => ({label: t(entry.route),
        rows: entry.times.map(time => ({time, past: time < now}))}))}/>}
  </section>)}</div>;
}

// ── 頁面 ─────────────────────────────────────────────────
const TABS = {bikes: 'YouBike', campus: '校園公車', shuttle: '南大區間車', city: '對外公車'};
const TAB_ICONS = {bikes: 'bike', campus: 'bus', shuttle: 'bus', city: 'bus'};

export function Transport({token, t, header, revision: refreshed = 0}) {
  const [revision, setRevision] = useState(0);
  const {data, error} = useData('transport', token, revision + refreshed);
  const bikes = useLiveBikes(data?.bikes);
  const geometry = useGeometry();
  const [tab, setTab] = useState('bikes');
  // 每分鐘自動更新一次；按右上角可以立刻更新
  useEffect(() => {
    const timer = setInterval(() => setRevision(value => value + 1), 60_000);
    return () => clearInterval(timer);
  }, []);
  const refresh = <button className="secondary icon-square" aria-label={t('重新整理')} title={t('重新整理')}
    onClick={event => {
      setRevision(value => value + 1);
      if (!reducedMotion()) event.currentTarget.firstElementChild.animate([{rotate: '0deg'}, {rotate: '360deg'}],
        {duration: 600, easing: 'cubic-bezier(.25, 1, .5, 1)'});
    }}><Icon name="refresh" size={20}/></button>;
  const stations = bikes?.length ? bikes : geometry?.bikes || [];
  return <>{header?.(refresh)}<section className="card transport">
    <div className="tabs transport-tabs" role="group" aria-label={t('校園通勤')}>{Object.entries(TABS).map(([key, title]) =>
      <button key={key} aria-pressed={tab === key} onClick={() => setTab(key)}>
        <Icon name={TAB_ICONS[key]} size={18}/><span>{t(title)}</span></button>)}</div>
    {error && <p role="alert">{t(error)}</p>}
    {!data && !error && <p role="status" className="sr-only">{t('載入中')}</p>}
    {data?.expired && (tab === 'campus' || tab === 'shuttle') && <p className="notice">{t('時刻表已過適用期間，班次可能已變更，請至總務處網站確認')}</p>}
    {tab === 'bikes' && <BikeView stations={stations} geometry={geometry} t={t}/>}
    {tab === 'campus' && <CampusBusView geometry={geometry} campus={data?.campus} timetable={data?.campus_timetable} t={t}/>}
    {tab === 'shuttle' && <ShuttleView geometry={geometry} shuttle={data?.shuttle} t={t}/>}
    {tab === 'city' && <CityBusView city={data?.city} guides={data?.city_guides} timetables={data?.city_timetables} t={t}/>}
  </section></>;
}
