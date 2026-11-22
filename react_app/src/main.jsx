import React, {useEffect, useMemo, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createClient} from '@supabase/supabase-js';
import {query, request, useData} from './api';
import Map from './Map';
import {Agenda, CalendarGroups, Timetable} from './Schedule';
import {Expenses, Transport} from './Community';
import './site.css';

const languages = {'zh-TW': '繁體中文', en: 'English', my: 'မြန်မာဘာသာ', id: 'Bahasa Indonesia'};
const nav = [
  ['schedule', '行事曆', '▦'], ['expense', '分帳', '＄'], ['map', '地圖', '◈'],
  ['friends', '好友', '♧'], ['profile', '個人檔案', '◉'],
];

function viewName() {
  const page = location.hash.slice(1);
  return [...nav.map(([key]) => key), 'transport'].includes(page) ? page : 'map';
}

function Profile({profile, name, t, save, signOut, setNotice}) {
  const [departments, setDepartments] = useState({});
  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState(profile?.department || '');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    fetch('/departments.json').then(response => response.json()).then(setDepartments).catch(() => {});
  }, []);
  const options = Object.entries(departments).filter(([zh, en]) =>
    zh === department || (zh + ' ' + en).toLowerCase().includes(search.toLowerCase()));

  async function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const avatar = data.get('avatar');
    if (avatar?.size > 5_000_000) {
      setNotice('請上傳 5 MB 以下的照片。');
      return;
    }
    setBusy(true);
    try {
      const encoded = avatar?.size ? await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(avatar);
      }) : (data.get('remove_avatar') ? '' : null);
      await save({name: data.get('name'), department, friend_code: data.get('friend_code'),
        preferred_language: data.get('language'), share_schedule: data.has('sharing'), avatar: encoded});
    } catch {
      setNotice('無法儲存個人檔案，請稍後再試。');
    } finally {
      setBusy(false);
    }
  }
  return <section className="card"><h1>{t(profile ? '個人檔案' : '建立個人檔案')}</h1>
    {!profile && <p>選擇語言 · Choose your language · Pilih bahasa · ဘာသာစကား ရွေးပါ</p>}
    {profile?.avatar && <img className="avatar" src={profile.avatar} alt=""/>}
    <form onSubmit={submit}>
      <label>{t('偏好語言')}<select name="language" defaultValue={profile?.preferred_language || 'zh-TW'}>{Object.entries(languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>{t('暱稱')}<input required name="name" maxLength={20} defaultValue={profile?.name || name}/></label>
      <label>{t('搜尋或選擇系所')}<input type="search" value={search} onChange={event => setSearch(event.target.value)}/></label>
      <label>{t('系所')}<select required value={department} onChange={event => setDepartment(event.target.value)}><option value="">{t('選擇')}</option>
        {department && !(department in departments) && <option>{department}</option>}
        {options.map(([zh, en]) => <option key={zh} value={zh}>{zh} · {en}</option>)}</select></label>
      <label>{t('好友 ID')}<input name="friend_code" required maxLength={20} pattern="[A-Za-z0-9_]{3,20}" defaultValue={profile?.friend_code}/></label>
      <label>{t('上傳頭像')}<input type="file" name="avatar" accept="image/jpeg,image/png,image/webp"/></label>
      {profile?.avatar && <label><input type="checkbox" name="remove_avatar"/> {t('移除目前的頭像')}</label>}
      <label><input type="checkbox" name="sharing" defaultChecked={profile?.share_schedule}/> {t('讓已確認的好友查看我的課表')}</label>
      <button disabled={busy}>{t('儲存變更')}</button>
    </form>
    <button className="secondary" onClick={signOut}>{t('登出')}</button>
  </section>;
}

function Friends({token, revision, act, t}) {
  const {data, error} = useData('friends', token, revision);
  const [id, setId] = useState('');
  const friend = useData(id && query('friend-schedule', {id}), token, revision);
  return <section className="card"><h1>{t('好友')}</h1>
    <form className="inline" onSubmit={event => {
      event.preventDefault();
      act('friend-request', {code: new FormData(event.currentTarget).get('code')});
    }}><input name="code" placeholder={t('對方的好友 ID')} required/><button>{t('送出邀請')}</button></form>
    {error && <p role="alert">{t(error)}</p>}
    <h2>{t('待回覆邀請')}</h2>
    {(data?.incoming || []).map(item => <div className="row" key={item.id}><strong>{item.name}</strong><button onClick={() => act('friend-accept', {id: item.id})}>{t('接受')}</button></div>)}
    {data?.outgoing > 0 && <p>{t('{0} 份邀請等待對方確認').replace('{0}', data.outgoing)}</p>}
    <h2>{t('好友課表')}</h2>
    {(data?.friends || []).map(item => <button className="secondary" key={item.id} onClick={() => setId(item.id)}>{item.name}</button>)}
    {id && <Timetable courses={friend.data} error={friend.error} t={t}/>}
  </section>;
}

function Schedule({token, revision, act, t}) {
  const [tab, setTab] = useState('行程總覽');
  return <>
    <header><h1>{t('行事曆')}</h1></header>
    <div className="tabs">{['行程總覽','課表','揪團'].map(label => <button className={tab === label ? '' : 'secondary'} key={label} onClick={() => setTab(label)}>{t(label)}</button>)}</div>
    {tab === '行程總覽' && <Agenda {...{token, revision, act, t}}/>}
    {tab === '課表' && <Timetable {...{token, revision, act, t}}/>}
    {tab === '揪團' && <CalendarGroups {...{token, revision, act, t}}/>}
  </>;
}

function App() {
  const [client, setClient] = useState(null);
  const [session, setSession] = useState(undefined);
  const [page, setPage] = useState(viewName);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState('');
  const [catalogue, setCatalogue] = useState({});
  const token = session?.access_token;
  const {data: account, error} = useData('profile', token, revision);
  const language = account?.profile?.preferred_language || 'zh-TW';
  const messages = useMemo(() => catalogue[language] || {}, [catalogue, language]);
  const t = text => messages[text] || text;
  useEffect(() => {
    const update = () => setPage(viewName());
    addEventListener('hashchange', update);
    return () => removeEventListener('hashchange', update);
  }, []);
  useEffect(() => {
    let stopped = false;
    let listener;
    request('config').then(({url, key}) => {
      if (stopped) return;
      const supabase = createClient(url, key);
      setClient(supabase);
      listener = supabase.auth.onAuthStateChange((_event, active) => setSession(active)).data.subscription;
    }).catch(error => {if (!stopped) setNotice(error.message);});
    fetch('/interface-messages.tsv').then(response => response.text()).then(tsv => {
      if (stopped) return;
      const [header, ...rows] = tsv.trimEnd().split(/\r?\n/).map(line => line.split('\t'));
      setCatalogue(Object.fromEntries(header.slice(1).map((lang, index) =>
        [lang, Object.fromEntries(rows.map(row => [row[0], row[index + 1]]))])));
    }).catch(() => {});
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

  const feedback = (error || notice) && <div className="notice" role="alert">{t(error || notice)}</div>;
  if (!session) return <main className="landing">
    <div className="card"><h1>NTHU Friends</h1><p>{t('一起探索清大')}</p>
      <button disabled={!client || session === undefined} onClick={async () => {
        const {error} = await client.auth.signInWithOAuth({provider: 'google', options: {redirectTo: location.origin + '/'}});
        if (error) setNotice('服務暫時無法使用。');
      }}>{t('使用 Google 登入')}</button>{feedback}</div>
  </main>;

  const shared = {token, revision, act, t};
  return <>
    {feedback}
    {account?.profile && page === 'map' ? <Map key={account.profile.id} {...{token, t, messages}}/> :
      <main className="content">
        {!account ? <p role="status">{t('載入中')}</p> :
          !account.profile || page === 'profile' ? <Profile key={account.profile?.id || 'new'} profile={account.profile}
            name={account.name} t={t} signOut={signOut} setNotice={setNotice} save={body => act('profile', body)}/> :
          page === 'schedule' ? <Schedule {...shared}/> : page === 'expense' ? <Expenses {...shared}/> :
          page === 'transport' ? <Transport {...shared}/> : <Friends {...shared}/>}
      </main>}
    {account?.profile && <nav aria-label={t('設定')} className="dock">
      {nav.map(([key, label, icon]) => <a key={key} href={'#' + key} aria-current={page === key ? 'page' : undefined}
        className={key === 'map' ? 'dock-map' : ''}><span aria-hidden="true">{icon}</span>{t(label)}</a>)}
    </nav>}
    {account?.profile && page === 'map' && <a className="transport-link" href="#transport">{t('通勤資訊')}</a>}
  </>;
}

createRoot(document.getElementById('root')).render(<App/>);
