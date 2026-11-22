import React, {useState} from 'react';
import {query, useData} from './api';
import {InviteForm} from './Schedule';

const money = cents => new Intl.NumberFormat('zh-TW', {style:'currency',currency:'TWD',minimumFractionDigits:2}).format(cents / 100);

function csvField(value) {
  const field = String(value);
  return '"' + (/^[\s]*[=+@-]/.test(field) ? "'" : '') + field.replaceAll('"','""') + '"';
}

function exportTransfers(transfers, display, t) {
  const lines = [[t('付款人'), t('收款人'), 'TWD'], ...transfers.map(({sender, recipient, cents}) =>
    [display(sender), display(recipient), (cents / 100).toFixed(2)])];
  const url = URL.createObjectURL(new Blob(['\uFEFF' + lines.map(row => row.map(csvField).join(',')).join('\r\n')], {type:'text/csv;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'transfers.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Ledger({id, token, revision, act, t}) {
  const {data, error} = useData(query('ledger', {id}), token, revision);
  const [edit, setEdit] = useState(null);
  if (error) return <p role="alert">{t(error)}</p>;
  if (!data) return <p>{t('載入中')}</p>;
  const names = Object.entries(data.people);
  const display = key => data.people[key]?.name || '—';
  return <div className="ledger">
    <h2>{data.activity.name}</h2>
    <InviteForm names={data.invitees} t={t} submit={ids => act('activity-invite', {id, ids})}/>
    <details open={edit ? true : undefined} key={edit?.id || 'new'}><summary>{t(edit ? '編輯支出' : '＋ 新增支出').replace(/^＋\s*/, '')}</summary>
      <form onSubmit={async event => {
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
        <fieldset><legend>{t('**分攤權重**').replaceAll('*','')}</legend>{names.map(([key, person]) => <label key={key}>{person.name}<input type="number" min="0" max="100" required name={'w-' + key} defaultValue={edit ? edit.weights[key] || 0 : 1}/></label>)}</fieldset>
        <label>{t('備註（選填）')}<input name="note" maxLength={300} defaultValue={edit?.note}/></label>
        <button>{t('儲存支出')}</button>{edit && <button type="button" className="secondary" onClick={() => setEdit(null)}>{t('取消編輯')}</button>}
      </form>
    </details>
    <ul className="entries">{data.entries.map(entry => <li key={entry.id}>
      <div><b>{entry.title} · {money(entry.amount_cents)}</b><small>{entry.occurred_on} · {display(entry.payer_id)} {entry.note}</small></div>
      {entry.editable && <div><button className="secondary" onClick={() => setEdit(entry)}>{t('編輯')}</button><button className="secondary" onClick={() => {
        if (confirm(t('確認作廢'))) act('expense-void', {id, previous: entry});
      }}>{t('作廢')}</button></div>}
    </li>)}</ul>
    <h3>{t('結算')}</h3>
    <ul className="entries">{Object.entries(data.balances).map(([key, balance]) => <li key={key}>
      <span>{display(key)}</span><span>{money(balance)}</span>
    </li>)}</ul>
    {data.settlement.transfers.map(({sender, recipient, cents}) => <p key={sender + recipient}>{display(sender)} → {display(recipient)} · {money(cents)}</p>)}
    {!data.settlement.transfers.length && <p>{t('目前沒有需要轉帳的款項。')}</p>}
    {data.settlement.transfers.length > 0 && <button className="secondary" onClick={() => exportTransfers(data.settlement.transfers, display, t)}>{t('下載轉帳清單')}</button>}
  </div>;
}

export function Expenses({token, revision, act, t}) {
  const list = useData('activities', token, revision);
  const [id, setId] = useState('');
  const [joined, pending] = list.data || [[], []];
  return <section className="card">
    {list.error && <p role="alert">{t(list.error)}</p>}
    <form className="inline" onSubmit={async event => {
      event.preventDefault();
      const result = await act('activity-create', {name: new FormData(event.currentTarget).get('name')});
      if (result) setId(result.id);
    }}><input name="name" placeholder={t('活動名稱')} maxLength={60} required/><button>{t('建立活動')}</button></form>
    {pending.map(item => <div key={item.id} className="row"><b>{item.name}</b><button onClick={() => act('activity-respond', {id: item.id, accept: true})}>{t('接受')}</button>
      <button className="secondary" onClick={() => act('activity-respond', {id: item.id, accept: false})}>{t('婉拒')}</button></div>)}
    {joined.map(item => <button key={item.id} className={item.id === id ? '' : 'secondary'} onClick={() => setId(item.id)}>{item.name}</button>)}
    {id && <Ledger key={id} {...{id, token, revision, act, t}}/>}
  </section>;
}

export function Transport({token, t}) {
  const [revision, setRevision] = useState(0);
  const {data, error} = useData('transport', token, revision);
  const [tab, setTab] = useState('bikes');
  const [stop, setStop] = useState('');
  const titles = {bikes:'YouBike', campus:'校園公車', shuttle:'🏫 南大區間車', city:'🚉 對外公車'};
  const label = key => t(key).replace(/^[🏫🚉🔄]\s*/u, '');
  const stops = Object.keys(tab !== 'bikes' ? data?.[tab] || {} : {});
  const activeStop = stops.includes(stop) ? stop : stops[0];
  return <section className="card">
    <div className="tabs">{Object.entries(titles).map(([key,title]) => <button key={key} className={tab === key ? '' : 'secondary'} onClick={() => {setStop(''); setTab(key);}}>{label(title)}</button>)}</div>
    <button className="secondary" onClick={() => setRevision(value => value + 1)}>{label('🔄 重新整理')}</button>
    {error && <p role="alert">{t(error)}</p>}
    {data?.expired && (tab === 'campus' || tab === 'shuttle') && <p>{t('⚠️ 時刻表已過適用期間，班次可能已變更，請至總務處網站確認')}</p>}
    {tab === 'bikes' ? <ul className="entries">{(data?.bikes || []).map(station => <li key={station.uid || station.name}><b>{t(station.name)}</b>
      <span>{station.can_rent == null ? t('尚無即時資料') : t('{0} 輛可借 · {1} 格可還').replace('{0}',station.can_rent).replace('{1}',station.can_return)}</span></li>)}</ul> :
      <>{stops.length ? <select aria-label={t('查看發車站')} value={activeStop} onChange={event => setStop(event.target.value)}>
        {stops.map(name => <option key={name} value={name}>{t(name)}</option>)}</select> : data && <p>{t('目前沒有班次資訊')}</p>}
        <ul className="entries">{(data?.[tab]?.[activeStop] || []).map((item, index) => <li key={index}><b>{t(item.line || item.route)}</b><span>{item.time || ''} {t(item.wait_text || item.text || '')}</span></li>)}</ul></>}
  </section>;
}
