import React, {useState} from 'react';
import {query, request, useData} from './api';
import {Fold} from './ui';

function download(text, filename) {
  const url = URL.createObjectURL(new Blob([text], {type: 'text/calendar;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// 兩種方式把課表放進手機行事曆：
// 1. 下載 .ics：一次匯入，之後課表改了要再匯入一次。
// 2. 訂閱網址：Google 日曆、Apple 行事曆會定期重新讀取，課表或行程改了會自動同步。
export default function CalendarSync({token, t}) {
  const [revision, setRevision] = useState(0);
  const feed = useData('calendar-feed', token, revision);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const links = feed.data?.url ? feed.data : null;

  async function run(task, done) {
    setBusy(true);
    setMessage(null);
    try {
      await task();
      if (done) setMessage({ok: true, text: done});
    } catch (error) {
      setMessage({ok: false, text: error.message});
    } finally {
      setBusy(false);
    }
  }

  const exportFile = () => run(async () => {
    const result = await request(query('calendar-export', {lang: t.language}), token);
    download(result.ics, result.filename);
  }, '已下載 .ics 檔，用手機開啟即可加入行事曆。');

  const createLink = (reset) => {
    if (reset && !confirm(t('重設後，已經訂閱的舊連結會失效，需要重新訂閱。確定要重設嗎？'))) return;
    run(async () => {
      await request('calendar-feed-reset', token, {});
      setRevision(value => value + 1);
    }, reset ? '已重設訂閱連結。' : null);
  };

  const copy = () => run(() => navigator.clipboard.writeText(links.url), '已複製連結。');

  return <Fold className="card calendar-sync" title={t('同步到手機行事曆')}>
    <p>{t('把這學期的所有課程與你的行程加入 Google 日曆或 Apple 行事曆。放假日會自動略過。')}</p>
    <div className="sync-actions">
      <button type="button" disabled={busy} onClick={exportFile}>{t('下載 .ics')}</button>
      {!links && <button type="button" className="secondary" disabled={busy || !feed.data} onClick={() => createLink(false)}>
        {t('建立自動同步連結')}</button>}
    </div>
    {links && <div className="sync-links">
      <h3 className="section-title">{t('自動同步')}</h3>
      <div className="sync-actions">
        <a className="button" href={links.webcal}>{t('加入 Apple 行事曆')}</a>
        <a className="button" href={links.google} target="_blank" rel="noreferrer">{t('加入 Google 日曆')}</a>
        <button type="button" className="secondary" disabled={busy} onClick={copy}>{t('複製連結')}</button>
      </div>
      <ul className="end-notes">
        <li>{t('Apple 行事曆：在 iPhone 上點「加入 Apple 行事曆」，再按「訂閱」。')}</li>
        <li>{t('Google 日曆：用瀏覽器登入 Google 帳號後點「加入 Google 日曆」；Android 手機的日曆 App 會跟著同步。')}</li>
        <li>{t('日曆 App 每隔幾小時才會重新讀取，修改課表後不會立刻出現。')}</li>
        <li>{t('知道這個連結的人都能看到你的課表與行程，請不要公開分享。')}
          {' '}<button type="button" className="ghost inline-link" disabled={busy} onClick={() => createLink(true)}>{t('重設連結')}</button></li>
      </ul>
    </div>}
    {feed.error && <p role="alert">{t(feed.error)}</p>}
    {message && <p role={message.ok ? 'status' : 'alert'}>{t(message.text)}</p>}
  </Fold>;
}
