import React, {useEffect, useMemo, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createClient} from '@supabase/supabase-js';
import {query, request, useData} from './api';
import Map from './Map';
import Sheet from './Sheet';
import {Avatar} from './ui';
import {Doodle, HandFilter, Icon, Landscape} from './art';
import DepartmentPicker from './DepartmentPicker';
import AvatarCrop from './AvatarCrop';
import {Agenda, CalendarGroups, Timetable} from './Schedule';
import {Expenses, Transport} from './Community';
import {InstallApp, useAppInstall} from './InstallApp';
import interfaceMessages from '../../data/interface_messages.tsv?raw';
import './site.css';

// 介面翻譯直接打包進前端，後端還在喚醒時畫面文字也能立刻顯示。
const catalogue = (() => {
  const [header, ...rows] = interfaceMessages.trimEnd().split(/\r?\n/).map(line => line.split('\t'));
  return Object.fromEntries(header.slice(1).map((lang, index) =>
    [lang, Object.fromEntries(rows.map(row => [row[0], row[index + 1]]))]));
})();

// Supabase 網址與 publishable key 可在建置時提供，讓登入不必等後端。
const supabaseConfig = import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
  ? Promise.resolve({url: import.meta.env.VITE_SUPABASE_URL, key: import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY})
  : null;

const languages = {'zh-TW': '繁體中文', en: 'English', my: 'မြန်မာဘာသာ', id: 'Bahasa Indonesia'};
const nav = [
  ['map', '地圖', 'map'], ['schedule', '行事曆', 'calendar'], ['expense', '分帳', 'wallet'],
  ['friends', '好友', 'friends'], ['profile', '個人檔案', 'person'],
];
// 通勤資訊屬於地圖的延伸頁：從地圖面板進入，分頁列上仍標示「地圖」。
const subpages = {transport: 'map'};

function viewName() {
  const page = location.hash.slice(1);
  return nav.some(([key]) => key === page) || page in subpages ? page : 'map';
}

const pageHeaders = {
  schedule: ['行事曆', '查看行程、課表與好友共同空檔'],
  expense: ['活動分帳', '各自記帳，最後看誰需要轉給誰'],
  transport: ['校園通勤', '單車、校車與市區公車，出門前先看下一班'],
  friends: ['好友', '管理好友邀請，查看好友分享的課表'],
  profile: ['個人檔案', '編輯你的校園名片與課表分享設定'],
  welcome: ['校園生活，從地圖開始', '看見朋友在哪裡，也找到今天要去的地方'],
  onboarding: ['建立你的校園名片', '朋友會在地圖上看到這個暱稱'],
};

function PageHeader({page, t}) {
  const [title, subtitle] = pageHeaders[page];
  return <div className="sheet-title">
    <div>
      {subpages[page] && <a className="back-link" href={'#' + subpages[page]}>‹ {t('地圖')}</a>}
      <h1>{t(title)}</h1><p>{t(subtitle)}</p>
    </div>
    <Doodle name={page === 'onboarding' ? 'profile' : page}/>
  </div>;
}

// iOS 主畫面 App 使用半透明狀態列時，可視高度會少算狀態列那一段，畫面底部因此留白；
// 這時改用整個螢幕的高度。
function fitStandaloneHeight() {
  if (!navigator.standalone) return;
  const update = () => {
    const landscape = matchMedia('(orientation: landscape)').matches;
    const full = landscape ? Math.min(screen.width, screen.height) : Math.max(screen.width, screen.height);
    document.documentElement.style.setProperty('--app-height', Math.max(full, innerHeight) + 'px');
  };
  update();
  addEventListener('resize', update);
}

function Profile({profile, name, t, save, signOut, setNotice, install}) {
  const [department, setDepartment] = useState(profile?.department || '');
  const [busy, setBusy] = useState(false);
  const [crop, setCrop] = useState(null);
  const [removeAvatar, setRemoveAvatar] = useState(false);
  const cropVersion = useRef(0);
  const canvasRef = useRef(null);
  const fileInput = useRef(null);

  function selectAvatar(event) {
    const file = event.target.files[0];
    setNotice('');
    if (file?.size > 5_000_000) {
      event.target.value = '';
      setCrop(null);
      setNotice(t('請上傳 5 MB 以下的照片。'));
      return;
    }
    if (file) setRemoveAvatar(false);
    setCrop(file ? {file, key: ++cropVersion.current} : null);
  }

  async function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (crop && !canvasRef.current) {
      setNotice(t('請確認頭像裁切預覽已載入。'));
      return;
    }
    setBusy(true);
    try {
      const encoded = crop ? canvasRef.current.toDataURL('image/jpeg', .9).split(',')[1] : (removeAvatar ? '' : null);
      const result = await save({name: data.get('name'), department, friend_code: data.get('friend_code'),
        preferred_language: data.get('language'), share_schedule: data.get('sharing') === 'allow', avatar: encoded});
      if (result) {
        if (fileInput.current) fileInput.current.value = '';
        setCrop(null);
        setRemoveAvatar(false);
      }
    } catch {
      setNotice('無法儲存個人檔案，請稍後再試。');
    } finally {
      setBusy(false);
    }
  }
  return <section className="card">
    {!profile && <p>選擇語言 · Choose your language · Pilih bahasa · ဘာသာစကား ရွေးပါ</p>}
    {profile?.avatar && !removeAvatar && <img className="avatar" src={profile.avatar} alt=""/>}
    <form onSubmit={submit}>
      <label>{t('偏好語言')}<select name="language" defaultValue={profile?.preferred_language || 'zh-TW'}>{Object.entries(languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>{t('暱稱')}<input required name="name" maxLength={20} defaultValue={profile?.name || name}/></label>
      <DepartmentPicker value={department} original={profile?.department} onChange={setDepartment} t={t}/>
      <label>{t('好友 ID')}<input name="friend_code" required maxLength={20} pattern="[A-Za-z0-9_]{3,20}" defaultValue={profile?.friend_code}/></label>
      <div className="avatar-upload">
        <label>{t('上傳頭像')}<input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp"
          onChange={selectAvatar} disabled={busy}/></label>
        {(profile?.avatar || crop) && <button type="button" className="secondary" disabled={busy}
          onClick={() => {
            fileInput.current.value = '';
            setCrop(null);
            setRemoveAvatar(!removeAvatar && !!profile?.avatar);
          }}>{t(removeAvatar ? '取消移除' : '移除頭像')}</button>}
      </div>
      {crop && <AvatarCrop key={crop.key} file={crop.file} canvasRef={canvasRef} t={t}/>}
      <label>{t('課表分享')}
        <select name="sharing" defaultValue={profile?.share_schedule ? 'allow' : 'private'}>
          <option value="allow">{t('讓已確認的好友查看我的課表')}</option>
          <option value="private">{t('僅自己可查看')}</option>
        </select>
      </label>
      <button disabled={busy}>{t('儲存變更')}</button>
    </form>
    <div className="profile-footer">
      {install}
      <button className="secondary" onClick={signOut}>{t('登出')}</button>
    </div>
  </section>;
}

function Friends({token, revision, act, t}) {
  const {data, error} = useData('friends', token, revision);
  const [id, setId] = useState('');
  const friend = useData(id && query('friend-schedule', {id}), token, revision);
  const selected = data?.friends.find(item => item.id === id);
  if (selected) return <section className="card friend-schedule-card">
    <div><button type="button" className="secondary" onClick={() => setId('')}>{t('返回好友清單')}</button></div>
    <h2>{selected.name} · {t('好友課表')}</h2>
    {friend.data === undefined && !friend.error && <p role="status">{t('載入中')}</p>}
    <Timetable courses={friend.data} error={friend.error} t={t}/>
  </section>;
  return <div className="stack">
    <section className="card">
      <h2>{t('新增好友')}</h2>
      <form className="inline" onSubmit={event => {
        event.preventDefault();
        act('friend-request', {code: new FormData(event.currentTarget).get('code')});
      }}><input name="code" aria-label={t('對方的好友 ID')} placeholder={t('對方的好友 ID')} required/><button>{t('送出邀請')}</button></form>
      {error && <p role="alert">{t(error)}</p>}
      {data?.outgoing > 0 && <p role="status">{t('{0} 份邀請等待對方確認').replace('{0}', data.outgoing)}</p>}
    </section>
    {data?.incoming.length > 0 && <section className="card">
      <h2>{t('待回覆邀請')}</h2>
      <div>{data.incoming.map(item => <div className="row invite" key={item.id}>
        <strong>{item.name}</strong><button onClick={() => act('friend-accept', {id: item.id})}>{t('接受')}</button>
      </div>)}</div>
    </section>}
    <section className="card">
      <h2>{t('好友清單')}</h2>
      {data?.friends.length === 0 && <p role="status">{t('目前還沒有好友。')}</p>}
      <ul className="friend-list">
        {(data?.friends || []).map(item => <li key={item.id}>
          <Avatar person={item}/>
          <div className="friend-identity">
            <strong>{item.name}</strong>
            {item.department && <span className="friend-department">{item.department}</span>}
          </div>
          <button type="button" className="secondary icon-button" onClick={() => setId(item.id)}
            aria-label={item.name + ' · ' + t('好友課表')} title={t('好友課表')}>
            <Icon name="calendar"/>
          </button>
        </li>)}
      </ul>
    </section>
  </div>;
}

function Schedule({token, revision, act, t}) {
  const [tab, setTab] = useState('行程總覽');
  return <>
    <div className="tabs schedule-tabs" role="group" aria-label={t('行事曆')}>{['行程總覽','課表','揪團'].map(label =>
      <button aria-pressed={tab === label} key={label} onClick={() => setTab(label)}>{t(label)}</button>)}</div>
    {tab === '行程總覽' && <Agenda {...{token, revision, act, t}}/>}
    {tab === '課表' && <Timetable {...{token, revision, act, t}}/>}
    {tab === '揪團' && <CalendarGroups {...{token, revision, act, t}}/>}
  </>;
}

function App() {
  const install = useAppInstall();
  const [client, setClient] = useState(null);
  const [session, setSession] = useState(undefined);
  const [page, setPage] = useState(viewName);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState('');
  const token = session?.access_token;
  const {data: account, error} = useData('profile', token, revision);
  const language = account?.profile?.preferred_language || 'zh-TW';
  const messages = useMemo(() => catalogue[language] || {}, [language]);
  const t = text => messages[text] || text;
  useEffect(() => {
    const update = () => setPage(viewName());
    addEventListener('hashchange', update);
    return () => removeEventListener('hashchange', update);
  }, []);
  useEffect(() => {
    let stopped = false;
    let listener;
    (supabaseConfig || request('config')).then(({url, key}) => {
      if (stopped) return;
      const supabase = createClient(url, key);
      setClient(supabase);
      listener = supabase.auth.onAuthStateChange((_event, active) => setSession(active)).data.subscription;
    }).catch(error => {if (!stopped) setNotice(error.message);});
    return () => {stopped = true; listener?.unsubscribe();};
  }, []);
  useEffect(() => {document.documentElement.lang = language;}, [language]);

  async function act(action, body) {
    setNotice('');
    try {
      const result = await request(action, token, body);
      setRevision(value => value + 1);
      return result;
    } catch (error) {
      setNotice(error.message);
      return null;
    }
  }

  async function signOut() {
    if (account?.profile) await act('presence', {online: false});
    await client.auth.signOut();
    location.hash = '';
  }

  const feedback = (error || notice) && <div className="toast" role="alert">{t(error || notice)}</div>;
  const backdrop = <div className="backdrop"><Landscape/><HandFilter/></div>;
  if (!session) return <div className="app">
    {backdrop}
    <div className="login-hero">
      <span className="app-mark" aria-hidden="true"/>
      <strong>NTHU<br/>Friends</strong>
    </div>
    <section className="sheet sheet-static login">
      <div className="login-copy">
        <h1>{t('一起探索清大')}</h1>
        <p>{t('登入後即可查看好友位置與校園 3D 地圖。')}</p>
      </div>
      <button className="login-button" disabled={!client || session === undefined} onClick={async () => {
        const {error} = await client.auth.signInWithOAuth({provider: 'google', options: {redirectTo: location.origin + '/'}});
        if (error) setNotice('服務暫時無法使用。');
      }}>{t('使用 Google 登入')}</button>
      <InstallApp {...install}/>
    </section>
    {feedback}
  </div>;

  if (!account?.profile) return <div className="app">
    {backdrop}
    <section className="sheet sheet-static sheet-tall">
      {account && <PageHeader page="onboarding" t={t}/>}
      <div className="sheet-body">
        {!account ? <p role="status">{t('載入中')}</p> : <Profile key="new" profile={null}
          name={account.name} t={t} signOut={signOut} setNotice={setNotice} save={body => act('profile', body)}
          install={<InstallApp {...install} language={language}/>}/>}
      </div>
    </section>
    {feedback}
  </div>;

  const shared = {token, revision, act, t};
  return <div className="app">
    <HandFilter/>
    <Map key={account.profile.id} active={page === 'map'} name={account.profile.name} {...{token, t, messages}}/>
    {page !== 'map' && <Sheet key={page} defaultSnap="full" label={t(pageHeaders[page][0])}
      header={<PageHeader page={page} t={t}/>}>
      {page === 'profile' ? <Profile key={account.profile.id} profile={account.profile}
        name={account.name} t={t} signOut={signOut} setNotice={setNotice} save={body => act('profile', body)}
        install={<InstallApp {...install} language={language}/>}/> :
        page === 'schedule' ? <Schedule {...shared}/> : page === 'expense' ? <Expenses {...shared}/> :
        page === 'transport' ? <Transport {...shared}/> : <Friends {...shared}/>}
    </Sheet>}
    {feedback}
    <nav aria-label={t('設定')} className="tabbar">
      {nav.map(([key, label, icon]) => <a key={key} href={'#' + key}
        aria-current={page === key ? 'page' : subpages[page] === key ? 'true' : undefined}>
        <Icon name={icon} size={26}/><span className="tab-label">{t(label)}</span></a>)}
    </nav>
  </div>;
}

fitStandaloneHeight();
createRoot(document.getElementById('root')).render(<App/>);

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(error => {
    console.warn('NTHU Friends could not register its service worker.', error);
  });
}
