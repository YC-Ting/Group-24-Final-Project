import React, {useEffect, useLayoutEffect, useMemo, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createClient} from '@supabase/supabase-js';
import {invalidate, prefetch, query, request, settled, useData, usePending} from './api';
import Map, {CatLoader} from './Map';
import {Avatar, Fold} from './ui';
import {PullRefresh, setDirection, watchTabs} from './motion';
import {HandFilter, Icon} from './art';
import DepartmentPicker from './DepartmentPicker';
import AvatarCrop from './AvatarCrop';
import {Agenda, Timetable, monday} from './Schedule';
import Welcome from './Welcome';
import FriendsHub, {FRIEND_TABS, useInviteCounts} from './FriendsHub';
import {Transport} from './Transport';
import {InstallApp, useAppInstall} from './InstallApp';
import Tutorial from './Tutorial';
import Exploration from './Exploration';
import CalendarSync from './CalendarSync';
import {createTranslator} from './localization';
import './site.css';

// Supabase 網址與 publishable key 可在建置時提供，讓登入不必等後端。
const supabaseConfig = import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
  ? Promise.resolve({url: import.meta.env.VITE_SUPABASE_URL, key: import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY})
  : null;

const languages = {'zh-TW': '繁體中文', en: 'English', my: 'မြန်မာဘာသာ', id: 'Bahasa Indonesia'};
const nav = [
  ['map', '地圖', 'map'], ['schedule', '行事曆', 'calendar'], ['friends', '好友', 'friends'],
  ['transport', '通勤', 'bus'], ['profile', '個人檔案', 'person'],
];
// 不在分頁列上、從個人檔案點進去的子頁面：[子頁面]: 所屬分頁
const subpages = {'profile-edit': 'profile'};
// 舊網址：分帳原本是獨立分頁，現在收進「好友 → 分帳」
const legacy = {expense: 'friends/expense'};

// 網址 #friends/groups 這類「頁面/頁籤」：好友頁的三個頁籤都能直接用網址開啟
function readRoute() {
  let hash = decodeURIComponent(location.hash.slice(1));
  if (hash in legacy) {
    hash = legacy[hash];
    history.replaceState(null, '', '#' + hash);
  }
  const [page, tab] = hash.split('/');
  if (page === 'friends') return {page, tab: FRIEND_TABS.some(([key]) => key === tab) ? tab : FRIEND_TABS[0][0]};
  return {page: nav.some(([key]) => key === page) || page in subpages ? page : 'map', tab: ''};
}

// 分頁本身只放標題；第一次遇到、需要說明的頁面才有副標題
const pageHeaders = {
  schedule: ['行事曆'],
  transport: ['校園通勤'],
  friends: ['好友'],
  profile: ['個人檔案'],
  'profile-edit': ['編輯個人檔案'],
  welcome: ['校園生活，從地圖開始', '看見朋友在哪裡，也找到今天要去的地方'],
  onboarding: ['建立你的校園名片', '朋友會在地圖上看到這個暱稱'],
};

// action：放在標題右上角的按鈕（例如通勤頁的重新整理）
function PageHeader({page, t, action}) {
  const [title, subtitle] = pageHeaders[page];
  const parent = subpages[page];
  return <div className="sheet-title">
    <div>
      {parent && <a className="back-link" href={'#' + parent}><Icon name="back" size={18}/>{t(pageHeaders[parent][0])}</a>}
      <h1>{t(title)}</h1>{subtitle && <p>{t(subtitle)}</p>}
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

const FRIEND_CODE = /^[A-Za-z0-9_]{3,20}$/;

function Profile({profile, name, suggestedCode, t, save, signOut, setNotice, install, defaultLanguage = 'zh-TW'}) {
  const [code, setCode] = useState(profile?.friend_code || suggestedCode || '');
  useEffect(() => {if (!profile && suggestedCode) setCode(current => current || suggestedCode);}, [profile, suggestedCode]);
  const codeValid = FRIEND_CODE.test(code);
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
    // 照片會先在手機上縮小、裁切成 256 px 再上傳，所以原檔大一點也沒關係
    if (file.size > 30_000_000) {
      setNotice(t('請上傳 30 MB 以下的照片。'));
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
    } catch {
      setNotice('無法儲存個人檔案，請稍後再試。');
    } finally {
      setBusy(false);
    }
  }
  // 版面像手機設定頁：頭像置中、點頭像換照片，下面是「標籤｜值」一列一列的清單
  return <div className="stack profile-edit">
    <div className="avatar-editor">
      <button type="button" className="avatar-button" disabled={busy} onClick={() => fileInput.current.click()}
        aria-label={t(shownAvatar ? '更換頭像' : '上傳頭像')}>
        {shownAvatar ? <img className="avatar" src={shownAvatar} alt=""/> :
          <span className="avatar avatar-empty" aria-hidden="true">{Array.from(profile?.name || name || '?')[0]}</span>}
        <span className="avatar-camera" aria-hidden="true"><Icon name="camera" size={18}/></span>
      </button>
      {(profile?.avatar || cropped) && <button type="button" className="ghost avatar-remove" disabled={busy} onClick={() => {
        if (cropped) setCropped(null);
        else setRemoveAvatar(!removeAvatar);
      }}>{t(removeAvatar && !cropped ? '取消移除' : '移除頭像')}</button>}
      <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={selectAvatar}/>
      {cropped && <small>{t('按「儲存變更」後才會更新頭像。')}</small>}
    </div>
    {pending && <AvatarCrop file={pending} t={t} onCancel={() => setPending(null)} onApply={url => {
      setCropped(url);
      setRemoveAvatar(false);
    }}/>}
    <form onSubmit={submit} className="stack">
      <div className="card settings-group">
        <label className="settings-row"><span>{t('暱稱')}</span>
          <input required name="name" maxLength={20} defaultValue={profile?.name || name}/></label>
        <DepartmentPicker className="settings-row" value={department} original={profile?.department} onChange={setDepartment} t={t}/>
        <label className="settings-row"><span>{t('我的好友 ID')}</span>
          <input name="friend_code" required maxLength={20} pattern="[A-Za-z0-9_]{3,20}"
            value={code} onChange={event => setCode(event.target.value.replace(/\s/g, ''))} aria-invalid={code !== '' && !codeValid}
            aria-describedby="friend-code-rule" autoCapitalize="characters" autoComplete="off" spellCheck={false}/>
          <small id="friend-code-rule" className={code !== '' && !codeValid ? 'field-error' : undefined}>
            {t('格式：3–20 個英文字母、數字或底線（_），不分大小寫，例如 MING_2026。')}</small>
          {!profile && <small>{t('已先幫你產生一個，可以直接使用，也可以改成好記的。')}</small>}</label>
      </div>
      <div className="card settings-group">
        <label className="settings-row"><span>{t('偏好語言')}</span>
          <select name="language" defaultValue={profile?.preferred_language || defaultLanguage}>{Object.entries(languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label className="settings-row"><span>{t('課表分享')}</span>
          <select name="sharing" defaultValue={profile?.share_schedule ? 'allow' : 'private'}>
            <option value="allow">{t('讓已確認的好友查看我的課表')}</option>
            <option value="private">{t('僅自己可查看')}</option>
          </select>
        </label>
      </div>
      <button disabled={busy || !codeValid}>{t(busy ? '儲存中…' : '儲存變更')}</button>
    </form>
    {(install || signOut) && <div className="profile-footer">
      {install}
      <button className="secondary" onClick={signOut}>{t('登出')}</button>
    </div>}
  </div>;
}

// 校園名片：掛繩識別證的造型（Figma「profile-card」），配色沿用 App 的米白與松綠
function ProfileBadge({profile, t}) {
  const [copied, setCopied] = useState(false);
  return <section className="id-badge" aria-label={t('個人檔案')}>
    <span className="id-strap" aria-hidden="true"/>
    <div className="id-card">
      <span className="id-slot" aria-hidden="true"/>
      <a className="icon-button id-edit" href="#profile-edit" aria-label={t('編輯個人檔案')} title={t('編輯個人檔案')}>
        <Icon name="pencil" size={20}/></a>
      <div className="id-name">
        <h2>{profile.name}</h2>
        {profile.department && <p>{profile.department}</p>}
      </div>
      <Avatar person={profile}/>
      <button type="button" className="ghost id-code" onClick={async () => {
        try {
          await navigator.clipboard.writeText(profile.friend_code);
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        } catch { /* 不支援就算了 */ }
      }}>
        <small>{t('我的好友 ID')}</small>
        <span><strong>{profile.friend_code}</strong><em aria-live="polite">{t(copied ? '已複製' : '複製')}</em></span>
      </button>
    </div>
  </section>;
}

// 自己看的個人檔案：名片、探索進度，右上角鉛筆進入編輯頁
function ProfileHome({profile, t, token, revision, install, signOut, onTutorial}) {
  return <>
    <ProfileBadge profile={profile} t={t}/>
    <Exploration {...{token, revision, t}}/>
    <div className="profile-footer">
      {install}
      <button className="ghost" onClick={onTutorial}>{t('使用教學')}</button>
      <button className="ghost" onClick={signOut}>{t('登出')}</button>
    </div>
  </>;
}

function OwnFriendCode({code, t}) {
  const [copied, setCopied] = useState(false);
  if (!code) return null;
  const message = t('加我為 NTHU Friends 好友，我的好友 ID 是 {0}').replace('{0}', code);
  return <div className="own-code">
    <div>
      <span className="own-code-label">{t('我的好友 ID')}</span>
      <strong className="own-code-value">{code}</strong>
      <small>{t('把這個 ID 給朋友，對方在下方輸入就能加你。')}</small>
    </div>
    <div className="own-code-actions">
      <button type="button" className="secondary" onClick={async () => {
        try {await navigator.clipboard.writeText(code); setCopied(true); setTimeout(() => setCopied(false), 2000);} catch { /* 不支援就算了 */ }
      }}>{t(copied ? '已複製' : '複製')}</button>
      {navigator.share && <button type="button" className="secondary" onClick={() =>
        navigator.share({text: message}).catch(() => {})}>{t('分享')}</button>}
    </div>
  </div>;
}

function Friends({token, revision, act, t, profile, setPing}) {
  const {data, error} = useData('friends', token, revision);
  const [id, setId] = useState('');
  const friend = useData(id && query('friend-schedule', {id, layout: 1, lang: t.language}), token, revision);
  const selected = data?.friends.find(item => item.id === id);
  if (selected) return <section className="card friend-schedule-card">
    <div><button type="button" className="secondary" onClick={() => setId('')}>{t('返回好友清單')}</button></div>
    <h2>{selected.name} · {t('好友課表')}</h2>
    {friend.data === undefined && !friend.error && <p role="status">{t('載入中')}</p>}
    <Timetable timetable={friend.data} error={friend.error} t={t}/>
  </section>;
  return <div className="stack">
    {error && <p role="alert">{t(error)}</p>}
    {data?.incoming.length > 0 && <section className="card">
      <h2>{t('待回覆邀請')}</h2>
      <div>{data.incoming.map(item => <div className="row invite" key={item.id}>
        <strong>{item.name}</strong><button onClick={() => act('friend-accept', {id: item.id})}>{t('接受')}</button>
      </div>)}</div>
    </section>}
    {/* 還沒有好友時直接展開；有好友之後收成一行，讓名單留在最前面 */}
    {(data || error) && <Fold className="card" title={t('新增好友')} defaultOpen={!data?.friends.length}
      summary={data?.outgoing > 0 ? t('{0} 份邀請等待對方確認').replace('{0}', data.outgoing) : null}>
      <OwnFriendCode code={profile?.friend_code} t={t}/>
      <form className="inline" onSubmit={event => {
        event.preventDefault();
        act('friend-request', {code: new FormData(event.currentTarget).get('code')});
      }}><input name="code" aria-label={t('對方的好友 ID')} placeholder={t('對方的好友 ID')} required/><button>{t('送出邀請')}</button></form>
    </Fold>}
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
          {/* 兩顆按鈕都寫出文字，不必猜用途 */}
          <button type="button" className="ghost friend-action" onClick={async () => {
            if (await act('poke', {id: item.id})) setPing({text: t('已向{0}打招呼').replace('{0}', item.name)});
          }} aria-label={t('向{0}打招呼').replace('{0}', item.name)}>
            <Icon name="wave" size={18}/><span>{t('打招呼')}</span>
          </button>
          <button type="button" className="ghost friend-action" onClick={() => setId(item.id)}
            aria-label={item.name + ' · ' + t('好友課表')}>
            <Icon name="calendar" size={18}/><span>{t('課表')}</span>
          </button>
        </li>)}
      </ul>
    </section>
  </div>;
}

// 揪團搬到「好友 → 揪團」；行事曆標題旁留一個「找共同空檔」捷徑直接開過去
function Schedule({token, revision, act, t}) {
  const [tab, setTab] = useState('行程總覽');
  return <>
    <div className="tabs schedule-tabs" role="group" aria-label={t('行事曆')}>{['行程總覽','課表'].map(label =>
      <button aria-pressed={tab === label} key={label} onClick={() => setTab(label)}>{t(label)}</button>)}</div>
    {tab === '行程總覽' && <Agenda {...{token, revision, act, t}}/>}
    {tab === '課表' && <Timetable {...{token, revision, act, t}}/>}
    <CalendarSync {...{token, t}}/>
  </>;
}

function FreeTimeShortcut({t}) {
  return <a className="button secondary header-shortcut" href="#friends/groups">
    <Icon name="friends" size={18}/><span>{t('找共同空檔')}</span></a>;
}

// 上次讀到的名片存在這台裝置：下次打開時先用它把整個 App 畫出來，
// 不必等伺服器（Render 免費方案冷啟動可能要一分鐘）回應才能點分頁。
const ACCOUNT_KEY = 'nthu-friends-account:';
function cachedAccount(userId) {
  try {
    return userId ? JSON.parse(localStorage.getItem(ACCOUNT_KEY + userId)) : null;
  } catch {
    return null;
  }
}

// 回到地圖時，剛才那一頁先留著淡出，不會一瞬間消失；從地圖打開頁面則是淡入
const LEAVE_MS = 200;
function usePageTrail(route) {
  const [trail, setTrail] = useState({route, from: null, leaving: false});
  let now = trail;
  if (trail.route !== route) {
    const samePage = trail.route.page === route.page;
    now = {route, from: samePage ? trail.from : trail.route, leaving: !samePage && route.page === 'map'};
    setTrail(now);
  }
  useEffect(() => {
    if (!trail.leaving) return;
    const timer = setTimeout(() => setTrail(current => ({...current, leaving: false})), LEAVE_MS);
    return () => clearTimeout(timer);
  }, [trail]);
  // 子頁面往右進、返回往左退；底欄各頁之間的方向由 watchTabs 依順序決定
  useLayoutEffect(() => {
    if (route.page in subpages) setDirection(1);
    else if (now.from?.page in subpages) setDirection(-1);
  }, [route.page]);
  return {shown: now.leaving ? now.from : route, leaving: now.leaving, fromMap: now.from?.page === 'map'};
}

function App() {
  const install = useAppInstall();
  const [client, setClient] = useState(null);
  const [session, setSession] = useState(undefined);
  const [route, setRoute] = useState(readRoute);
  const {page} = route;
  const {shown: {page: shownPage, tab: friendTab}, leaving, fromMap} = usePageTrail(route);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState('');
  const [ping, setPing] = useState(null);  // 打招呼、靠近好友等短暫提示
  const busy = usePending();
  useEffect(() => {
    if (!ping) return;
    const timer = setTimeout(() => setPing(null), ping.sticky ? 12000 : 4000);
    return () => clearTimeout(timer);
  }, [ping]);
  // 'required'：第一次使用一定要看完；'replay'：從個人檔案重看，可以略過
  const [tutorial, setTutorial] = useState(false);
  const token = session?.access_token;
  const userId = session?.user?.id;
  const {data: freshAccount, error} = useData('profile', token, revision);
  useEffect(() => {
    if (!userId || !freshAccount) return;
    try {
      if (freshAccount.profile) localStorage.setItem(ACCOUNT_KEY + userId, JSON.stringify({profile: freshAccount.profile, name: freshAccount.name}));
      else localStorage.removeItem(ACCOUNT_KEY + userId);
    } catch { /* 存不了就下次再等伺服器 */ }
  }, [userId, freshAccount]);
  const account = freshAccount || cachedAccount(userId);
  const profile = account?.profile;
  const [chosenLanguage, setChosenLanguage] = useState(savedLanguage);
  const language = account?.profile?.preferred_language || chosenLanguage || 'zh-TW';
  // 第一次在這台裝置打開 App（已有名片）也強制看完教學；以伺服器的資料為準
  const hasProfile = Boolean(freshAccount?.profile);
  useEffect(() => {
    if (hasProfile && !tutorialDone()) setTutorial(current => current || 'required');
  }, [hasProfile]);
  // 名片載入後，趁空檔先抓各分頁會用到的資料，第一次切過去就不必等
  useEffect(() => {
    if (!hasProfile || !token) return;
    const lang = account.profile.preferred_language || 'zh-TW';
    prefetch(['friends', 'activities', 'groups', 'exploration', 'transport', 'calendar-feed',
      query('agenda', {week: monday(), lang}), query('schedule', {layout: 1, lang})], token);
  }, [hasProfile, token]);
  const t = useMemo(() => createTranslator(language), [language]);
  // 好友、揪團、分帳三類待回覆邀請：底欄顯示總數，好友頁各頁籤顯示自己的數量
  const invites = useInviteCounts(hasProfile ? token : '', revision);
  const messages = t.messages;
  useEffect(() => {
    const update = () => setRoute(current => {
      const next = readRoute();
      return next.page === current.page && next.tab === current.tab ? current : next;
    });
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
      invalidate();
      setRevision(value => value + 1);
      return result;
    } catch (error) {
      setNotice(error.message);
      // 失敗時也重新讀取，畫面才會和伺服器上的實際狀態一致
      invalidate();
      setRevision(value => value + 1);
      return null;
    }
  }

  // 下拉刷新：重新讀取這一頁的資料，讀完才收起轉圈
  async function refresh() {
    setNotice('');
    invalidate();
    setRevision(value => value + 1);
    const failure = await settled();
    if (failure) setNotice(failure.message);
  }

  async function signOut() {
    if (account?.profile) await act('presence', {online: false});
    await client.auth.signOut();
    location.hash = '';
  }

  const feedback = <>
    <div className={'progress-bar' + (busy ? ' is-busy' : '')} aria-hidden="true"/>
    {(error || notice) && <div className="toast" role="alert">{t(error || notice)}
      <button type="button" className="toast-close" aria-label={t('關閉')} onClick={() => setNotice('')}>×</button></div>}
    {ping && !(error || notice) && <div className="toast toast-ping" role="status">
      <Icon name="wave" size={20}/><span>{ping.text}</span>
      {ping.action && <button type="button" className="toast-action" onClick={() => {ping.action.run(); setPing(null);}}>{ping.action.label}</button>}
    </div>}
  </>;
  const backdrop = <div className="backdrop"><img src="/app/static/campus-preview.webp" alt=""/><HandFilter/></div>;
  if (!session) return <div className="app">
    <Welcome t={t} install={install} ready={Boolean(client) && session !== undefined} signIn={async () => {
      const {error} = await client.auth.signInWithOAuth({provider: 'google', options: {redirectTo: location.origin + '/'}});
      if (error) setNotice('服務暫時無法使用。');
    }}/>
    {feedback}
  </div>;

  // 還沒建立名片、也還沒選過語言：先問偏好語言
  if (freshAccount && !freshAccount.profile && !chosenLanguage) return <div className="app">
    <LanguagePicker onChoose={key => {
      try {localStorage.setItem(LANGUAGE_KEY, key);} catch { /* 存不了就只在這次使用 */ }
      setChosenLanguage(key);
    }}/>
    {feedback}
  </div>;

  // 確定還沒有名片才進入建立名片；還不知道（伺服器還沒回應、這台裝置也沒有紀錄）時先進主畫面
  if (freshAccount && !freshAccount.profile) return <div className="app">
    {backdrop}
    <section className="sheet sheet-static sheet-tall">
      <PageHeader page="onboarding" t={t}/>
      <div className="sheet-body">
        {<Profile key="new" profile={null}
          name={freshAccount.name} suggestedCode={freshAccount.suggested_code} t={t} defaultLanguage={chosenLanguage || 'zh-TW'} signOut={signOut} setNotice={setNotice} save={async body => {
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
    <Map key={userId} active={page === 'map'} me={profile} {...{token, t, messages, act, setPing}}/>
    {shownPage !== 'map' && <main className={'page' + (leaving ? ' is-leaving' : fromMap ? ' from-map' : '')} key={shownPage} inert={leaving}
      aria-label={t(pageHeaders[shownPage][0])}><PullRefresh onRefresh={refresh} label={t('載入中')}>
      {shownPage !== 'transport' && <PageHeader page={shownPage} t={t} action={shownPage === 'schedule' ? <FreeTimeShortcut t={t}/> : null}/>}
      {(shownPage === 'profile' || shownPage === 'profile-edit') && !profile ? <section className="card"><CatLoader t={t}/></section> :
        shownPage === 'profile' ? <ProfileHome {...shared} profile={profile} signOut={signOut}
          install={<InstallApp {...install} language={language}/>} onTutorial={() => setTutorial('replay')}/> :
        shownPage === 'profile-edit' ? <Profile key={profile.id} profile={profile} name={account.name} t={t} setNotice={setNotice}
          save={async body => {
            const result = await act('profile', body);
            if (result) location.hash = 'profile';
            return result;
          }}/> :
        shownPage === 'schedule' ? <Schedule {...shared}/> :
        shownPage === 'transport' ? <Transport {...shared} header={action => <PageHeader page={shownPage} t={t} action={action}/>}/> :
        <FriendsHub {...shared} tab={friendTab} counts={invites} language={language}
          list={<Friends {...shared} profile={profile} setPing={setPing}/>}/>}
    </PullRefresh></main>}
    {feedback}
    {tutorial && <Tutorial t={t} required={tutorial === 'required'} onClose={() => {
      if (tutorial === 'required') markTutorialDone();
      setTutorial(false);
    }}/>}
    <nav aria-label={t('設定')} className="tabbar">
      {nav.map(([key, label, icon]) => {
        const count = key === 'friends' ? invites.total : 0;
        return <a key={key} href={'#' + key} aria-current={(subpages[page] || page) === key ? 'page' : undefined}
          title={t(label)} aria-label={count ? t(label) + ' · ' + t('{0} 則待回覆邀請').replace('{0}', count) : t(label)}>
          <span className="tab-icon">
            {key === 'profile' && profile ? <Avatar person={profile}/> : <Icon name={icon} size={27}/>}
            {count > 0 && <span className="count-badge tab-badge" aria-hidden="true">{count > 99 ? '99+' : count}</span>}
          </span></a>;
      })}
    </nav>
  </div>;
}

watchTabs(document.body);
createRoot(document.getElementById('root')).render(<App/>);

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(error => {
    console.warn('NTHU Friends could not register its service worker.', error);
  });
}
