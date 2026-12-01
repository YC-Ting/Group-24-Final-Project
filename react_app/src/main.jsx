import React, {useEffect, useMemo, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createClient} from '@supabase/supabase-js';
import {query, request, useData} from './api';
import Map from './Map';
import {Avatar} from './ui';
import {HandFilter, Icon} from './art';
import DepartmentPicker from './DepartmentPicker';
import AvatarCrop from './AvatarCrop';
import {Agenda, CalendarGroups, Timetable} from './Schedule';
import Welcome from './Welcome';
import {Expenses, Transport} from './Community';
import {InstallApp, useAppInstall} from './InstallApp';
import Tutorial from './Tutorial';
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
  ['transport', '通勤資訊', 'bus'], ['friends', '好友', 'friends'], ['profile', '個人檔案', 'person'],
];

function viewName() {
  const page = location.hash.slice(1);
  return nav.some(([key]) => key === page) ? page : 'map';
}

const pageHeaders = {
  schedule: ['行事曆', '查看行程、課表與好友共同空檔'],
  expense: ['活動分帳', '各自記帳，找出最少轉帳次數'],
  transport: ['校園通勤', '單車、校車與市區公車，出門前先看下一班'],
  friends: ['好友', '管理好友邀請，查看好友分享的課表'],
  profile: ['個人檔案', '編輯你的校園名片與課表分享設定'],
  welcome: ['校園生活，從地圖開始', '看見朋友在哪裡，也找到今天要去的地方'],
  onboarding: ['建立你的校園名片', '朋友會在地圖上看到這個暱稱'],
};

// action：放在標題右上角的按鈕（例如通勤頁的重新整理）
function PageHeader({page, t, action}) {
  const [title, subtitle] = pageHeaders[page];
  return <div className="sheet-title">
    <div>
      <h1>{t(title)}</h1><p>{t(subtitle)}</p>
    </div>
    {action}
  </div>;
}

// 第一次登入時選的語言：建立名片前就用這個語言顯示，並帶入名片的「偏好語言」
const LANGUAGE_KEY = 'nthu-friends-language';
function savedLanguage() {
  try {return localStorage.getItem(LANGUAGE_KEY) || '';} catch {return '';}
}

function LanguagePicker({onChoose}) {
  return <div className="welcome language-picker">
    <div className="welcome-hero">
      <span className="welcome-badge"><img src="/pwa/icon-192.png" alt=""/></span>
      <h1>選擇語言</h1>
      <p>Choose your language · Pilih bahasa · ဘာသာစကား ရွေးပါ</p>
    </div>
    <div className="welcome-body language-options" role="group" aria-label="Language">
      {Object.entries(languages).map(([key, label]) => <button type="button" key={key} lang={key}
        onClick={() => onChoose(key)}>{label}</button>)}
    </div>
  </div>;
}

// 記住這台裝置已看完使用教學（無痕模式存不了時，下次開啟會再顯示一次）
const TUTORIAL_KEY = 'nthu-friends-tutorial-done';
function tutorialDone() {
  try {return localStorage.getItem(TUTORIAL_KEY) === '1';} catch {return false;}
}
function markTutorialDone() {
  try {localStorage.setItem(TUTORIAL_KEY, '1');} catch { /* 存不了就算了 */ }
}

// 新 ID 只能用英文字母與數字；舊規則建立、含底線的 ID 仍允許原樣保留（大小寫不拘）。
function friendIdPattern(current) {
  const strict = '[A-Za-z0-9]{3,20}';
  if (!current?.includes('_')) return strict;
  const legacy = Array.from(current, char => /[A-Za-z]/.test(char) ? `[${char.toUpperCase()}${char.toLowerCase()}]` : char).join('');
  return `${strict}|${legacy}`;
}

function Profile({profile, name, t, save, signOut, setNotice, install, onTutorial, defaultLanguage = 'zh-TW'}) {
  const [department, setDepartment] = useState(profile?.department || '');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(null);   // 選好、還在裁切中的檔案
  const [cropped, setCropped] = useState(null);   // 裁切完成、尚未儲存的頭像（data URL）
  const [removeAvatar, setRemoveAvatar] = useState(false);
  const fileInput = useRef(null);

  function selectAvatar(event) {
    const file = event.target.files[0];
    event.target.value = '';
    setNotice('');
    if (!file) return;
    if (file.size > 5_000_000) {
      setNotice(t('請上傳 5 MB 以下的照片。'));
      return;
    }
    setPending(file);
  }

  const shownAvatar = cropped || (!removeAvatar && profile?.avatar);

  async function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    try {
      const encoded = cropped ? cropped.split(',')[1] : (removeAvatar ? '' : null);
      const result = await save({name: data.get('name'), department, friend_code: data.get('friend_code'),
        preferred_language: data.get('language'), share_schedule: data.get('sharing') === 'allow', avatar: encoded});
      if (result) {
        setCropped(null);
        setRemoveAvatar(false);
      }
    } catch (error) {
      setNotice(error.message ? t(error.message) : t('無法儲存個人檔案，請稍後再試。'));
    } finally {
      setBusy(false);
    }
  }
  return <section className="card">
    <div className="avatar-editor">
      {shownAvatar ? <img className="avatar" src={shownAvatar} alt=""/> :
        <span className="avatar avatar-empty" aria-hidden="true">{Array.from(profile?.name || name || '?')[0]}</span>}
      <div className="avatar-actions">
        <button type="button" className="secondary" disabled={busy} onClick={() => fileInput.current.click()}>
          {t(shownAvatar ? '更換頭像' : '上傳頭像')}</button>
        {(profile?.avatar || cropped) && <button type="button" className="ghost" disabled={busy} onClick={() => {
          if (cropped) setCropped(null);
          else setRemoveAvatar(!removeAvatar);
        }}>{t(removeAvatar && !cropped ? '取消移除' : '移除頭像')}</button>}
        <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={selectAvatar}/>
      </div>
      {cropped && <small>{t('按「儲存變更」後才會更新頭像。')}</small>}
    </div>
    {pending && <AvatarCrop file={pending} t={t} onCancel={() => setPending(null)} onApply={url => {
      setCropped(url);
      setRemoveAvatar(false);
    }}/>}
    <form onSubmit={submit}>
      <label>{t('偏好語言')}<select name="language" defaultValue={profile?.preferred_language || defaultLanguage}>{Object.entries(languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>{t('暱稱')}<input required name="name" maxLength={20} defaultValue={profile?.name || name}/></label>
      <DepartmentPicker value={department} original={profile?.department} onChange={setDepartment} t={t}/>
      <label>{t('好友 ID')}<input name="friend_code" required maxLength={20} pattern={friendIdPattern(profile?.friend_code)}
        placeholder={t('例如 ABC123')} title={t('3 到 20 個英文字母或數字，不分大小寫，且不能與他人重複。')} defaultValue={profile?.friend_code}/>
        <small className="hint">{t('3 到 20 個英文字母或數字，不分大小寫，且不能與他人重複。')}</small>
        {profile?.friend_code?.includes('_') && <small className="hint">{t('你目前的好友 ID 含有底線，仍可繼續使用；若要修改，新的 ID 只能使用英文字母或數字。')}</small>}</label>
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
      {onTutorial && <button className="secondary" onClick={onTutorial}>{t('使用教學')}</button>}
      <button className="secondary" onClick={signOut}>{t('登出')}</button>
    </div>
  </section>;
}

function Friends({token, revision, act, t}) {
  const {data, error} = useData('friends', token, revision);
  const [id, setId] = useState('');
  const friend = useData(id && query('friend-schedule', {id, layout: 1}), token, revision);
  const selected = data?.friends.find(item => item.id === id);
  if (selected) return <section className="card friend-schedule-card">
    <div><button type="button" className="secondary" onClick={() => setId('')}>{t('返回好友清單')}</button></div>
    <h2>{selected.name} · {t('好友課表')}</h2>
    {friend.data === undefined && !friend.error && <p role="status">{t('載入中')}</p>}
    <Timetable timetable={friend.data} error={friend.error} t={t}/>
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
  // 'required'：第一次使用一定要看完；'replay'：從個人檔案重看，可以略過
  const [tutorial, setTutorial] = useState(false);
  const token = session?.access_token;
  const {data: account, error} = useData('profile', token, revision);
  const [chosenLanguage, setChosenLanguage] = useState(savedLanguage);
  const language = account?.profile?.preferred_language || chosenLanguage || 'zh-TW';
  // 第一次在這台裝置打開 App（已有名片）也強制看完教學
  const hasProfile = Boolean(account?.profile);
  useEffect(() => {
    if (hasProfile && !tutorialDone()) setTutorial(current => current || 'required');
  }, [hasProfile]);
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
      // 失敗時也重新讀取，畫面才會和伺服器上的實際狀態一致
      setRevision(value => value + 1);
      return null;
    }
  }

  async function signOut() {
    if (account?.profile) await act('presence', {online: false});
    await client.auth.signOut();
    location.hash = '';
  }

  const feedback = (error || notice) && <div className="toast" role="alert">{t(error || notice)}</div>;
  const backdrop = <div className="backdrop"><img src="/app/static/campus-preview.webp" alt=""/><HandFilter/></div>;
  if (!session) return <div className="app">
    <Welcome t={t} install={install} ready={Boolean(client) && session !== undefined} signIn={async () => {
      const {error} = await client.auth.signInWithOAuth({provider: 'google', options: {redirectTo: location.origin + '/'}});
      if (error) setNotice('服務暫時無法使用。');
    }}/>
    {feedback}
  </div>;

  // 還沒建立名片、也還沒選過語言：先問偏好語言
  if (account && !account.profile && !chosenLanguage) return <div className="app">
    <LanguagePicker onChoose={key => {
      try {localStorage.setItem(LANGUAGE_KEY, key);} catch { /* 存不了就只在這次使用 */ }
      setChosenLanguage(key);
    }}/>
    {feedback}
  </div>;

  if (!account?.profile) return <div className="app">
    {backdrop}
    <section className="sheet sheet-static sheet-tall">
      {account && <PageHeader page="onboarding" t={t}/>}
      <div className="sheet-body">
        {!account ? <p role="status">{t('載入中')}</p> : <Profile key="new" profile={null}
          name={account.name} t={t} defaultLanguage={chosenLanguage || 'zh-TW'} signOut={signOut} setNotice={setNotice} save={async body => {
            const result = await act('profile', body);
            if (result) setTutorial('required');
            return result;
          }}
          install={<InstallApp {...install} language={language}/>}/>}
      </div>
    </section>
    {feedback}
  </div>;

  const shared = {token, revision, act, t};
  return <div className="app">
    <HandFilter/>
    <Map key={account.profile.id} active={page === 'map'} {...{token, t, messages}}/>
    {page !== 'map' && <main className="page" key={page} aria-label={t(pageHeaders[page][0])}><div className="page-scroll"><div className="page-inner">
      {page !== 'transport' && <PageHeader page={page} t={t}/>}
      {page === 'profile' ? <Profile key={account.profile.id} profile={account.profile}
        name={account.name} t={t} signOut={signOut} setNotice={setNotice} save={body => act('profile', body)}
        install={<InstallApp {...install} language={language}/>} onTutorial={() => setTutorial('replay')}/> :
        page === 'schedule' ? <Schedule {...shared}/> : page === 'expense' ? <Expenses {...shared} language={language}/> :
        page === 'transport' ? <Transport {...shared} header={action => <PageHeader page={page} t={t} action={action}/>}/> : <Friends {...shared}/>}
    </div></div></main>}
    {feedback}
    {tutorial && <Tutorial t={t} required={tutorial === 'required'} onClose={() => {
      if (tutorial === 'required') markTutorialDone();
      setTutorial(false);
    }}/>}
    <nav aria-label={t('設定')} className="tabbar">
      {nav.map(([key, label, icon]) => <a key={key} href={'#' + key} aria-current={page === key ? 'page' : undefined}>
        <Icon name={icon} size={24}/><span className="tab-label">{t(label)}</span></a>)}
    </nav>
  </div>;
}

createRoot(document.getElementById('root')).render(<App/>);

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(error => {
    console.warn('NTHU Friends could not register its service worker.', error);
  });
}
