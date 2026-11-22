import React, {useState} from 'react';
import {query, useData} from './api';

const days = ['一','二','三','四','五','六','日'];
const periods = ['1','2','3','4','n','5','6','7','8','9','a','b','c','d'];
const clock = value => [Math.floor(value / 60), value % 60].map(x => String(x).padStart(2, '0')).join(':');
const minutes = value => value.split(':').map(Number).reduce((h, m) => h * 60 + m);
const localDate = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date());
const addDays = (value, delta) => new Date(Date.parse(value + 'T00:00:00Z') + delta * 86400000).toISOString().slice(0, 10);
const monday = () => {
  const date = localDate();
  return addDays(date, -((new Date(date).getUTCDay() + 6) % 7));
};

function WeekPicker({week, setWeek, t}) {
  return <div className="week-picker">
    <button aria-label={t('上一週')} onClick={() => setWeek(addDays(week, -7))}>‹</button>
    <strong>{week} – {addDays(week, 6)}</strong>
    <button className="secondary" onClick={() => setWeek(monday())}>{t('今天')}</button>
    <button aria-label={t('下一週')} onClick={() => setWeek(addDays(week, 7))}>›</button>
  </div>;
}

function timeLanes(blocks) {
  const items = [...blocks].sort((a,b) => a.start - b.start || b.end - a.end);
  const result = [];
  let cluster = [];
  let ends = [];
  function flush() {
    result.push(...cluster.map(item => ({...item, lanes: ends.length})));
    ends = [];
    cluster = [];
  }
  for (const block of items) {
    if (ends.length && Math.max(...ends) <= block.start) flush();
    const available = ends.findIndex(end => end <= block.start);
    const lane = available < 0 ? ends.length : available;
    ends[lane] = block.end;
    cluster.push({...block, lane});
  }
  flush();
  return result;
}

function WeekGrid({data, week, t, available = false}) {
  const [full, setFull] = useState(false);
  const dates = days.map((_, index) => addDays(week, index));
  const all = Object.values(data || {}).flat().filter(block => block.start !== 0 || block.end !== 1440);
  const start = full ? 0 : (available ? 480 : Math.min(420, ...all.map(block => Math.floor(block.start / 60) * 60)));
  const finish = full ? 1440 : (available ? 1320 : Math.max(1380, ...all.map(block => Math.ceil(block.end / 60) * 60)));
  const hours = (finish - start) / 60;
  return <>
    {available && <label><input type="checkbox" checked={full} onChange={event => setFull(event.target.checked)}/> {t('顯示全天時段')}</label>}
    <div className="grid-scroll"><div className="week-grid">
      <div className="day-axis">GMT+8</div>
      {dates.map((date, i) => <div className={'day-heading' + (date === localDate() ? ' today' : '')} key={date}>{t('星期' + days[i])}<b>{date.slice(5).replace('-', '/')}</b></div>)}
      {!available && <><div className="day-axis">{t('全天')}</div>{dates.map(date => <div className="all-day" key={date}>
        {(data?.[date] || []).filter(block => block.start === 0 && block.end === 1440).map((block, i) => <small className={'block-' + block.kind} key={i}>{block.title}</small>)}
      </div>)}</>}
      <div className="time-axis" style={{height: hours * 48}}>{Array.from({length: hours}, (_, i) => <span key={i}>{clock(start + i * 60)}</span>)}</div>
      {dates.map(date => <div className="time-day" key={date} style={{height: hours * 48}}>
        {timeLanes((data?.[date] || []).filter(block => (available || block.start !== 0 || block.end !== 1440) && block.start < finish && block.end > start)
          .map(block => ({...block, start: Math.max(start, block.start), end: Math.min(finish, block.end)}))).map((block, i) => {
            const title = available ? t('大家都有空') : block.title;
            const time = clock(block.start) + '–' + clock(block.end);
            return <div tabIndex={0} title={title + ' · ' + time + (block.detail ? ' · ' + block.detail : '')} className={'time-block block-' + block.kind} key={i}
              style={{top: (block.start - start) * .8, height: (block.end - block.start) * .8, left: (100 * block.lane / block.lanes) + '%', width: (100 / block.lanes) + '%'}}>
              <b>{title}</b><small>{time}</small></div>;
          })}
      </div>)}
    </div></div>
  </>;
}

export function Agenda({token, revision, act, t}) {
  const [week, setWeek] = useState(monday);
  const {data, error} = useData(query('agenda', {week}), token, revision);
  return <section className="card"><WeekPicker {...{week, setWeek, t}}/>
    {error && <p role="alert">{t(error)}</p>}
    <details><summary>{t('新增行程')}</summary><form onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const fields = Object.fromEntries(new FormData(form));
      let start = fields.allDay ? 0 : minutes(fields.start);
      let end = fields.allDay ? 1440 : minutes(fields.end);
      if (end < start) end += 1440;
      if (await act('event-add', {...fields, start_minute: start, end_minute: end})) form.reset();
    }}>
      <label>{t('行程名稱')}<input name="title" required maxLength={80}/></label>
      <label>{t('行程日期')}<input name="event_date" type="date" required defaultValue={week} key={week}/></label>
      <label><input type="checkbox" name="allDay"/> {t('全天')}</label>
      <div className="inline"><label>{t('開始時間')}<input name="start" type="time" required defaultValue="09:00"/></label><label>{t('結束時間')}<input name="end" type="time" required defaultValue="10:00"/></label></div>
      <label>{t('重複頻率')}<select name="recurrence">{Object.entries({once:'一次性',daily:'每天',weekly:'每週',biweekly:'每兩週',monthly:'每月'}).map(([key,label]) => <option value={key} key={key}>{t(label)}</option>)}</select></label>
      <label>{t('重複截止日（選填）')}<input name="repeat_until" type="date"/></label><button>{t('儲存行程')}</button>
    </form></details>
    <WeekGrid data={data?.days} {...{week, t}}/>
    <details><summary>{t('管理本週行程')}</summary>{(data?.events || []).map(event => <div className="row" key={event.id}>
      <span>{event.title} · {event.event_date}</span><button className="secondary" onClick={() => {
        if (confirm(t('刪除行程或整個循環'))) act('event-remove', {id: event.id});
      }}>{t('刪除行程或整個循環')}</button></div>)}</details>
  </section>;
}

function CourseRows({courses, action, t}) {
  return <ul className="entries">{courses.map(course => <li key={course.course_id}>
    <div><strong>{course.course_english_name && document.documentElement.lang !== 'zh-TW' ? course.course_english_name : course.course_name}</strong>
      <small>{Object.entries(course.course_time || {}).map(([day, slots]) => t('星期' + day) + ' ' + slots.join(',')).join(' · ')} {course.course_classroom}</small></div>
    {action && action(course)}
  </li>)}</ul>;
}

export function Timetable({token, revision, act, courses, error, t}) {
  const [search, setSearch] = useState('');
  const saved = useData(token ? 'schedule' : '', token, revision);
  const results = useData(search.trim() && token ? query('courses', {q: search}) : '', token);
  const friends = useData(token ? 'friends' : '', token, revision);
  const [id, setId] = useState('');
  const friend = useData(id && query('friend-schedule', {id}), token, revision);
  const shown = token ? saved.data : courses;
  const errorText = error || saved.error;
  const hasSlots = shown?.some(course => Object.values(course.course_time || {}).some(slots => slots.length));
  return <section className={token ? 'card' : ''}><h2>{t('每週課表')}</h2>
    {errorText && <p role="alert">{t(errorText)}</p>}
    {shown === null && <p>{t('這位好友尚未開放課表。')}</p>}
    {hasSlots && <div className="grid-scroll"><table className="timetable"><thead><tr><th>{t('課表')}</th>{days.map(day => <th key={day}>{t('星期' + day)}</th>)}</tr></thead>
      <tbody>{periods.map(period => <tr key={period}><th>{period}</th>{days.map(day => <td key={day}>{shown.filter(course => course.course_time?.[day]?.includes(period)).map(course => <div key={course.course_id}>{course.course_name}</div>)}</td>)}</tr>)}</tbody></table></div>}
    <CourseRows courses={shown || []} t={t} action={token && (course => <button className="secondary" onClick={() => act('course-remove', {id: course.course_id})}>{t('移除')}</button>)}/>
    {token && <>
      <details><summary>{t('搜尋課程')}</summary><input type="search" value={search} placeholder={t('輸入課名（中文或英文）')} onChange={event => setSearch(event.target.value)}/>
        <CourseRows courses={results.data || []} t={t} action={course => <button disabled={!!shown?.some(item => item.course_id === course.course_id)} onClick={() => act('course-add', {id: course.course_id})}>{t('加入課表')}</button>}/></details>
      <details><summary>{t('加入自訂課程')}</summary><form onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        const slots = Object.fromEntries(days.map(day => [day, data.getAll('period-' + day)]));
        if (await act('course-custom', {...Object.fromEntries(data), slots})) form.reset();
      }}>
        <label>{t('課名')}<input required name="title"/></label><label>{t('教室（選填）')}<input name="room"/></label>
        <label>{t('老師（選填）')}<input name="teacher"/></label>
        <label>{t('學分')}<input type="number" name="credits" defaultValue="0" min="0" max="30" step="0.5"/></label>
        <fieldset><legend>{t('上課星期（選填）')}</legend>{days.map(day => <details key={day}><summary>{t('星期' + day)}</summary>
          <div className="inline">{periods.map(period => <label key={period}><input type="checkbox" name={'period-' + day} value={period}/> {period}</label>)}</div>
        </details>)}</fieldset>
        <button>{t('加入自訂課程')}</button>
      </form></details>
      <details><summary>{t('好友課表')}</summary>{(friends.data?.friends || []).map(person => <button key={person.id} className="secondary" onClick={() => setId(person.id)}>{person.name}</button>)}
        {id && <Timetable courses={friend.data} error={friend.error} t={t}/>}</details>
    </>}
  </section>;
}

export function InviteForm({names, submit, t}) {
  const entries = Object.entries(names || {});
  if (!entries.length) return null;
  return <details><summary>{t('邀請好友')}</summary><form onSubmit={event => {
    event.preventDefault(); submit(new FormData(event.currentTarget).getAll('friends'));
  }}>{entries.map(([id, name]) => <label key={id}><input type="checkbox" value={id} name="friends"/> {name?.name || name}</label>)}
    <button>{t('送出邀請')}</button></form></details>;
}

export function CalendarGroups({token, revision, act, t}) {
  const [id, setId] = useState('');
  const [week, setWeek] = useState(monday);
  const groups = useData('groups', token, revision);
  const free = useData(id && query('availability', {id, week}), token, revision);
  const [joined, pending] = groups.data || [[], []];
  return <section className="card"><h2>{t('揪團')}</h2>
    {(groups.error || free.error) && <p role="alert">{t(groups.error || free.error)}</p>}
    <form className="inline" onSubmit={async event => {
      event.preventDefault();
      const result = await act('group-create', {name: new FormData(event.currentTarget).get('name')});
      if (result) setId(result.id);
    }}><input required maxLength={60} name="name" placeholder={t('群組名稱')}/><button>{t('建立群組')}</button></form>
    {pending.map(group => <div className="row" key={group.id}><b>{group.name}</b>
      <button onClick={() => act('group-respond', {id: group.id, accept: true})}>{t('接受')}</button>
      <button className="secondary" onClick={() => act('group-respond', {id: group.id, accept: false})}>{t('婉拒')}</button>
    </div>)}
    {joined.map(group => <button className={id === group.id ? '' : 'secondary'} key={group.id} onClick={() => setId(group.id)}>{group.name}</button>)}
    {id && <><InviteForm names={free.data?.invitees} t={t} submit={ids => act('group-invite', {id, ids})}/>
      <WeekPicker {...{week, setWeek, t}}/>
      {free.data && <p>{Object.values(free.data.members).join(' · ')}</p>}
      {Object.keys(free.data?.members || {}).length >= 2 ? <WeekGrid available data={free.data.days} {...{week, t}}/> : free.data && <p>{t('至少兩位成員加入後才會顯示共同空檔。')}</p>}
    </>}
  </section>;
}
