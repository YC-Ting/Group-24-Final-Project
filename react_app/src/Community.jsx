import React, {useRef, useState} from 'react';
import {query, useData, useLiveBikes} from './api';
import {Icon} from './art';
import ReceiptScanner from './ReceiptScanner';

const money = cents => new Intl.NumberFormat('zh-TW', {style:'currency',currency:'TWD',minimumFractionDigits:2}).format(cents / 100);

function downloadTransfers(csv) {
  const url = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'transfers.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Ledger({id, token, revision, act, t, language, onDeleted}) {
  const {data, error} = useData(query('ledger', {id, lang: language}), token, revision);
  const [edit, setEdit] = useState(null);
  const [panel, setPanel] = useState(null);
  const [renaming, setRenaming] = useState(false);
  const expenseForm = useRef(null);
  if (error) return <p role="alert">{t(error)}</p>;
  if (!data) return <p role="status">{t('載入中')}</p>;
  const names = Object.entries(data.people);
  const display = key => data.people[key]?.name || '—';
  const archived = Boolean(data.activity.archived_at);
  const remaining = data.settlement.transfers;
  const completed = data.completed || [];
  const canFinish = !archived && !remaining.length && (completed.length > 0 || data.entries.length > 0);
  return <div className="stack">
    {archived && <div className="notice row"><span>{t('這個活動已封存。')}</span>
      <button className="secondary" onClick={() => act('activity-archive', {id, archived: false})}>{t('重新開啟')}</button></div>}

    {data.is_owner && !archived && <div className="rename-row">
      {renaming ? <form className="inline" onSubmit={async event => {
        event.preventDefault();
        if (await act('activity-rename', {id, name: new FormData(event.currentTarget).get('name')})) setRenaming(false);
      }}><input name="name" required maxLength={60} defaultValue={data.activity.name} aria-label={t('活動名稱')} autoFocus/>
        <button>{t('儲存')}</button>
        <button type="button" className="secondary" onClick={() => setRenaming(false)}>{t('取消')}</button></form>
        : <button type="button" className="ghost" onClick={() => setRenaming(true)}>{t('修改名稱')}</button>}
    </div>}

    <section className="ledger-section">
      <h3 className="section-title">{t('成員')}</h3>
      <ul className="member-chips">{names.map(([key, person]) => <li key={key}>
        {person.name}{person.guest && <small>{t('無帳號')}</small>}
        {/* 建立者可以移除成員；已經有支出紀錄的人伺服器會擋下並說明 */}
        {data.is_owner && !archived && key !== data.activity.owner_id && <button type="button" className="chip-remove"
          aria-label={t('移除{0}').replace('{0}', person.name)} onClick={() => {
            if (confirm(t('確定要把「{0}」移出活動嗎？').replace('{0}', person.name))) act('activity-remove-member', {id, member: key});
          }}>×</button>}
      </li>)}</ul>
      {/* 左：邀請好友，右：新增沒有帳號的成員；點了才展開對應的表單 */}
      {!archived && <div className="member-actions">
        <button type="button" className="secondary" aria-expanded={panel === 'invite'}
          onClick={() => setPanel(panel === 'invite' ? null : 'invite')}>{t('邀請好友')}</button>
        <button type="button" className="secondary" aria-expanded={panel === 'guest'}
          onClick={() => setPanel(panel === 'guest' ? null : 'guest')}>{t('新增成員')}</button>
      </div>}
      {!archived && panel === 'invite' && (Object.keys(data.invitees || {}).length ? <form onSubmit={async event => {
        event.preventDefault();
        if (await act('activity-invite', {id, ids: new FormData(event.currentTarget).getAll('friends')})) setPanel(null);
      }}><div className="checks">{Object.entries(data.invitees).map(([key, person]) => <label key={key}>
          <input type="checkbox" value={key} name="friends"/> {person?.name || person}</label>)}</div>
        <div><button>{t('送出邀請')}</button></div></form>
        : <p role="status">{t('你的好友都已加入或受邀了。')}</p>)}
      {!archived && panel === 'guest' && <form className="inline" onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        if (await act('activity-guest', {id, name: new FormData(form).get('name')})) {form.reset(); setPanel(null);}
      }}><input name="name" maxLength={20} required autoFocus aria-label={t('成員名稱（不需帳號）')} placeholder={t('成員名稱（不需帳號）')}/>
        <button>{t('新增')}</button></form>}
    </section>

    <section className="ledger-section">
      <h3 className="section-title">{t('支出')}</h3>
      <ul className="entries">{data.entries.map(entry => <li key={entry.id}>
        <div><strong>{entry.title}</strong> <span className="amount">{money(entry.amount_cents)}</span><small>{entry.occurred_on} · {display(entry.payer_id)} {entry.note}</small></div>
        {entry.editable && !archived && <div className="actions"><button className="secondary" onClick={() => setEdit(entry)}>{t('編輯')}</button><button className="secondary" onClick={() => {
          if (confirm(t('確定要刪除這筆支出嗎？'))) act('expense-void', {id, previous: entry});
        }}>{t('刪除')}</button></div>}
      </li>)}</ul>
      {!archived && <details open={edit ? true : undefined} key={edit?.id || 'new'}><summary>{t(edit ? '編輯支出' : '＋ 新增支出').replace(/^＋\s*/, '')}</summary>
      {!edit && <ReceiptScanner token={token} t={t} aiEnabled={data.receipt_ai} onDraft={draft => {
        // 掃描結果只是預填，使用者確認（或修改）後再按儲存
        const fields = expenseForm.current?.elements;
        if (!fields) return;
        const invoice = draft.invoice ? t('發票 {0}').replace('{0}', draft.invoice) : '';
        const title = !draft.title ? invoice : draft.item_count > 1
          ? t('{0} 等 {1} 項').replace('{0}', draft.title).replace('{1}', draft.item_count) : draft.title;
        if (title) fields.title.value = title.slice(0, 60);
        if (draft.amount) fields.amount.value = draft.amount;
        if (draft.date) fields.date.value = draft.date;
        if (invoice && !fields.note.value) fields.note.value = invoice;
      }}/>}
      <form ref={expenseForm} onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = Object.fromEntries(new FormData(form));
        const weights = Object.fromEntries(names.map(([key]) => [key, Number(values['w-' + key])]));
        const result = await act('expense-save', {...values, id, weights, previous: edit});
        if (result) {setEdit(null); form.reset();}
      }}>
        <label>{t('項目名稱')}<input required name="title" maxLength={60} defaultValue={edit?.title}/></label>
        <label>{t('金額（新台幣）')}<input required name="amount" type="number" min=".01" max="1000000" step=".01" defaultValue={edit ? edit.amount_cents / 100 : undefined}/></label>
        <label>{t('支出日期')}<input required name="date" type="date" defaultValue={edit?.occurred_on || new Date(Date.now() + 8 * 3600000).toISOString().slice(0,10)}/></label>
        <label>{t('付款人')}<select name="payer_id" defaultValue={edit?.payer_id}>{names.map(([key, person]) => <option value={key} key={key}>{person.name}</option>)}</select></label>
        <div className="weights-group" role="group" aria-labelledby={'weights-' + id}>
          <span className="weights-title" id={'weights-' + id}>{t('**分攤權重**').replaceAll('*','')}</span>
          <div className="weights">{names.map(([key, person]) => <label key={key}>{person.name}<input type="number" min="0" max="100" required name={'w-' + key} defaultValue={edit ? edit.weights[key] || 0 : 1}/></label>)}</div>
        </div>
        <label>{t('備註（選填）')}<input name="note" maxLength={300} defaultValue={edit?.note}/></label>
        <div className="actions"><button>{t('儲存支出')}</button>{edit && <button type="button" className="secondary" onClick={() => setEdit(null)}>{t('取消編輯')}</button>}</div>
      </form>
      </details>}
    </section>

    <section className="ledger-section">
    <h3 className="section-title">{t('結算')}</h3>
    <ul className="entries">{Object.entries(data.balances).map(([key, balance]) => <li key={key}>
      <span>{display(key)}</span><span className="amount">{money(balance)}</span>
    </li>)}</ul>

    </section>

    <section className="ledger-section">
    <h3 className="section-title">{t('轉帳')}</h3>
    {remaining.length + completed.length > 0 ? <ul className="entries transfers">
      {remaining.map(({sender, recipient, cents}) => <li key={sender + recipient}>
        <div><span>{display(sender)} → {display(recipient)}</span> <strong className="amount">{money(cents)}</strong></div>
        {!archived && <button className="secondary" onClick={() => act('expense-transfer', {id, sender, recipient, cents})}>{t('標記為完成')}</button>}
      </li>)}
      {completed.map(item => <li key={item.id} className="is-done">
        <div><span>{display(item.sender)} → {display(item.recipient)}</span> <strong className="amount">{money(item.cents)}</strong>
          <small>{t('已完成')}</small></div>
        {!archived && item.entry.editable && <button className="ghost" onClick={() => act('expense-void', {id, previous: item.entry})}>{t('復原')}</button>}
      </li>)}
    </ul> : <p role="status">{t('目前沒有需要轉帳的款項。')}</p>}
    {remaining.length > 0 && <div><button className="secondary" onClick={() => downloadTransfers(data.csv)}>{t('下載轉帳清單')}</button></div>}
    </section>

    {/* 結束這個活動：完成分帳（封存）或刪除，兩顆按鈕一直都在，按不了時說明原因 */}
    <section className="ledger-section">
      <h3 className="section-title">{t('結束活動')}</h3>
      <div className="end-actions">
        {!archived && <button className="finish-button" disabled={!canFinish}
          onClick={() => act('activity-archive', {id, archived: true})}>{t('完成分帳')}</button>}
        <button type="button" className="secondary danger-text" disabled={!data.is_owner} onClick={async () => {
          if (!confirm(t('確定要刪除「{0}」嗎？所有支出與轉帳紀錄都會刪除，無法復原。').replace('{0}', data.activity.name))) return;
          if (await act('activity-delete', {id})) onDeleted?.();
        }}>{t('刪除活動')}</button>
      </div>
      <ul className="end-notes">
        <li><strong>{t('完成分帳')}</strong>{t('：所有轉帳都標記完成後才能按。活動會移到封存區，紀錄都會保留，之後也能重新開啟。')}
          {!archived && !canFinish && <small>{t(remaining.length ? '還有 {0} 筆轉帳沒標記完成。' : '還沒有任何支出。').replace('{0}', remaining.length)}</small>}</li>
        <li><strong>{t('刪除活動')}</strong>{t('：只有建立者可以刪除，已經記了帳也能刪。所有支出、轉帳與成員都會永久刪除，無法復原。')}
          {!data.is_owner && <small>{t('你不是這個活動的建立者，所以不能刪除。')}</small>}</li>
      </ul>
    </section>
  </div>;
}

export function Expenses({token, revision, act, t, language}) {
  const list = useData('activities', token, revision);
  const [id, setId] = useState('');
  const [archiveId, setArchiveId] = useState('');
  const [creating, setCreating] = useState(false);
  const [joined, pending] = list.data || [[], []];
  const open = joined.filter(item => !item.archived_at);
  const archived = joined.filter(item => item.archived_at);
  const active = open.some(item => item.id === id) ? id : open[0]?.id || '';
  const showForm = creating || (list.data && !open.length);
  return <div className="stack">
    {list.error && <p role="alert">{t(list.error)}</p>}
    {pending.length > 0 && <section className="card">
      <h2>{t('待回覆邀請')}</h2>
      <div>{pending.map(item => <div key={item.id} className="row invite"><strong>{item.name}</strong>
        <button onClick={() => act('activity-respond', {id: item.id, accept: true})}>{t('接受')}</button>
        <button className="secondary" onClick={() => act('activity-respond', {id: item.id, accept: false})}>{t('婉拒')}</button>
      </div>)}</div>
    </section>}
    <div className="folder">
      <div className="folder-tabs">
        <div className="folder-tab-list" role="tablist" aria-label={t('活動分帳')}>
          {open.map(item => <button type="button" role="tab" key={item.id} aria-selected={!showForm && item.id === active}
            onClick={() => {setId(item.id); setCreating(false);}}>{item.name}</button>)}
        </div>
        <button type="button" className="folder-add" aria-label={t('建立活動')} title={t('建立活動')}
          aria-pressed={Boolean(showForm)} onClick={() => setCreating(!creating)}>＋</button>
      </div>
      <section className="card folder-body" role={showForm ? undefined : 'tabpanel'}>
        {showForm ? <form className="inline" onSubmit={async event => {
          event.preventDefault();
          const form = event.currentTarget;
          const result = await act('activity-create', {name: new FormData(form).get('name')});
          if (result) {setId(result.id); setCreating(false); form.reset();}
        }}><input name="name" aria-label={t('活動名稱')} placeholder={t('活動名稱')} maxLength={60} required autoFocus/>
          <button>{t('建立活動')}</button>
          {open.length > 0 && <button type="button" className="secondary" onClick={() => setCreating(false)}>{t('取消')}</button>}
        </form> : active ? <Ledger key={active} id={active} onDeleted={() => setId("")} {...{token, revision, act, t, language}}/> :
          <p role="status">{t('載入中')}</p>}
      </section>
    </div>
    {archived.length > 0 && <details className="archive">
      <summary>{t('封存區')}（{archived.length}）</summary>
      <div className="chips" role="group" aria-label={t('封存區')}>
        {archived.map(item => <button key={item.id} aria-pressed={item.id === archiveId}
          onClick={() => setArchiveId(item.id === archiveId ? '' : item.id)}>{item.name}</button>)}
      </div>
      {archived.some(item => item.id === archiveId) && <section className="card">
        <Ledger key={archiveId} id={archiveId} onDeleted={() => setArchiveId("")} {...{token, revision, act, t, language}}/>
      </section>}
    </details>}
  </div>;
}

export function Transport({token, t, header}) {
  const [revision, setRevision] = useState(0);
  const {data, error} = useData('transport', token, revision);
  const bikes = useLiveBikes(data?.bikes);
  const [tab, setTab] = useState('bikes');
  const [stop, setStop] = useState('');
  const titles = {bikes:'YouBike', campus:'校園公車', shuttle:'南大區間車', city:'對外公車'};
  const label = t;
  const stops = Object.keys(tab !== 'bikes' ? data?.[tab] || {} : {});
  const activeStop = stops.includes(stop) ? stop : stops[0];
  // 重新整理放在頁面標題右上角，正方形、只有圖示
  const refresh = <button className="secondary icon-square" aria-label={label('重新整理')} title={label('重新整理')}
    onClick={() => setRevision(value => value + 1)}><Icon name="refresh" size={20}/></button>;
  return <>{header?.(refresh)}<section className="card">
    <div className="tabs" role="group" aria-label={t('校園通勤')}>{Object.entries(titles).map(([key,title]) =>
      <button key={key} aria-pressed={tab === key} onClick={() => {setStop(''); setTab(key);}}>{label(title)}</button>)}</div>
    {tab !== 'bikes' && stops.length > 0 && <div className="chips stop-chips" role="group" aria-label={t('查看發車站')}>
      {stops.map(name => <button type="button" key={name} aria-pressed={name === activeStop} onClick={() => setStop(name)}>{t(name)}</button>)}
    </div>}
    {error && <p role="alert">{t(error)}</p>}
    {!data && !error && <p role="status">{t('載入中')}</p>}
    {data?.expired && (tab === 'campus' || tab === 'shuttle') && <p className="notice">{t('時刻表已過適用期間，班次可能已變更，請至總務處網站確認')}</p>}
    {tab === 'bikes' ? <ul className="entries">{(bikes || []).map(station => <li key={station.uid || station.name}><strong>{t(station.name)}</strong>
      <span>{station.can_rent == null ? t('尚無即時資料') : t('{0} 輛可借 · {1} 格可還').replace('{0}',station.can_rent).replace('{1}',station.can_return)}</span></li>)}</ul> :
      <>{!stops.length && data && <p role="status">{t('目前沒有班次資訊')}</p>}
        <ul className="entries">{(data?.[tab]?.[activeStop] || []).map((item, index) => <li key={index}><strong>{t(item.line || item.route)}</strong><span>{item.time || ''} {t(item.wait_text || item.text || '')}</span></li>)}</ul></>}
  </section></>;
}
