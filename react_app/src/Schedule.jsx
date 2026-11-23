import React, {useEffect, useId, useRef, useState} from 'react';
import {query, useData} from './api';
import usePinchZoom from './usePinchZoom';

const days = ['一','二','三','四','五','六','日'];
const periods = ['1','2','3','4','n','5','6','7','8','9','a','b','c','d'];
// Same bell schedule as PERIOD_TIMES in services/schedule.py.
const periodTimes = [
  '08:00–08:50', '09:00–09:50', '10:10–11:00', '11:10–12:00', '12:10–13:00',
  '13:20–14:10', '14:20–15:10', '15:30–16:20', '16:30–17:20', '17:30–18:20',
  '18:30–19:20', '19:30–20:20', '20:30–21:20', '21:30–22:20',
];
const clock = value => [Math.floor(value / 60), value % 60].map(x => String(x).padStart(2, '0')).join(':');
const minutes = value => value.split(':').map(Number).reduce((h, m) => h * 60 + m);
const localDate = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date());
const addDays = (value, delta) => new Date(Date.parse(value + 'T00:00:00Z') + delta * 86400000).toISOString().slice(0, 10);
const monday = () => {
  const date = localDate();
  return addDays(date, -((new Date(date).getUTCDay() + 6) % 7));
};

function WeekPicker({week, setWeek, t}) {
  const currentWeek = monday();
  return <div className="week-picker">
    <button className="week-step" aria-label={t('上一週')} onClick={() => setWeek(addDays(week, -7))}>‹</button>
    <strong>{week} – {addDays(week, 6)}</strong>
    <button className="week-step" aria-label={t('下一週')} onClick={() => setWeek(addDays(week, 7))}>›</button>
    {week !== currentWeek && <button className="secondary week-today" onClick={() => setWeek(currentWeek)}>{t('回到今天')}</button>}
  </div>;
}

function mergeAgendaCourses(blocks) {
  const startsByPreviousEnd = new Map(periodTimes.slice(1).map((range, index) =>
    [minutes(range.split('–')[0]), minutes(periodTimes[index].split('–')[1])]));
  const items = [...blocks].sort((a, b) => a.start - b.start);
  const merged = [];
  for (const block of items) {
    const previousEnd = startsByPreviousEnd.get(block.start);
    const matches = candidate => candidate.kind === 'course' && candidate.title === block.title &&
      candidate.detail === block.detail;
    const previous = block.kind === 'course' ? merged.filter(candidate =>
      matches(candidate) && candidate.end === previousEnd) : [];
    if (previous.length === 1 && items.filter(candidate => matches(candidate) && candidate.start === block.start).length === 1) {
      previous[0].end = block.end;
    } else {
      merged.push({...block});
    }
  }
  return merged;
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

function WeekGrid({data, week, t, available = false, onEvent}) {
  const [full, setFull] = useState(false);
  const scroller = useRef(null);
  const zoom = usePinchZoom(scroller);
  const hour = 48 * zoom;          // 每小時的高度（px）
  const perMinute = hour / 60;
  const dates = days.map((_, index) => addDays(week, index));
  const all = Object.values(data || {}).flat().filter(block => block.start !== 0 || block.end !== 1440);
  const start = full ? 0 : (available ? 480 : Math.min(420, ...all.map(block => Math.floor(block.start / 60) * 60)));
  const finish = full ? 1440 : (available ? 1320 : Math.max(1380, ...all.map(block => Math.ceil(block.end / 60) * 60)));
  const hours = (finish - start) / 60;
  return <>
    {available && <label><input type="checkbox" checked={full} onChange={event => setFull(event.target.checked)}/> {t('顯示全天時段')}</label>}
    <div className="grid-scroll" ref={scroller}><div className="week-grid" style={{'--zoom': zoom}}>
      <div className="day-axis">GMT+8</div>
      {dates.map((date, i) => <div className={'day-heading' + (date === localDate() ? ' today' : '')} key={date}>{t('星期' + days[i])}<b>{date.slice(5).replace('-', '/')}</b></div>)}
      {!available && <><div className="day-axis">{t('全天')}</div>{dates.map(date => <div className="all-day" key={date}>
        {(data?.[date] || []).filter(block => block.start === 0 && block.end === 1440).map((block, i) => block.event_id && onEvent ?
          <button type="button" className={'all-day-event block-' + block.kind} key={i} onClick={() => onEvent(block.event_id)}>{block.title}</button> :
          <small className={'block-' + block.kind} key={i}>{block.title}</small>)}
      </div>)}</>}
      <div className="time-axis" style={{height: hours * hour}}>{Array.from({length: hours}, (_, i) => <span key={i}>{clock(start + i * 60)}</span>)}</div>
      {dates.map(date => <div className="time-day" key={date} style={{height: hours * hour}}>
        {timeLanes((available ? data?.[date] || [] : mergeAgendaCourses(data?.[date] || [])).filter(block => (available || block.start !== 0 || block.end !== 1440) && block.start < finish && block.end > start)
          .map(block => ({...block, start: Math.max(start, block.start), end: Math.min(finish, block.end)}))).map((block, i) => {
            const title = available ? t('大家都有空') : block.title;
            const time = clock(block.start) + '–' + clock(block.end);
            const editable = !available && block.event_id && onEvent;
            return <div tabIndex={0} title={title + ' · ' + time + (block.detail ? ' · ' + block.detail : '')}
              className={'time-block block-' + block.kind + (editable ? ' editable' : '')} key={i}
              role={editable ? 'button' : undefined}
              onClick={editable ? () => onEvent(block.event_id) : undefined}
              onKeyDown={editable ? event => {if (event.key === 'Enter' || event.key === ' ') {event.preventDefault(); onEvent(block.event_id);}} : undefined}
              style={{top: (block.start - start) * perMinute, height: (block.end - block.start) * perMinute, left: (100 * block.lane / block.lanes) + '%', width: (100 / block.lanes) + '%'}}>
              <b>{title}</b><small>{time}</small></div>;
          })}
      </div>)}
    </div></div>
  </>;
}

const RECURRENCES = {once: '一次性', daily: '每天', weekly: '每週', biweekly: '每兩週', monthly: '每月'};

// 新增與編輯共用的行程視窗；event 有 id 時是編輯模式。
function EventDialog({event, date, act, t, onClose}) {
  const ref = useRef(null);
  const titleId = useId();
  const editing = Boolean(event?.id);
  const [allDay, setAllDay] = useState(event ? event.start_minute === 0 && event.end_minute === 1440 : false);
  const [recurrence, setRecurrence] = useState(event?.recurrence || 'once');
  const [busy, setBusy] = useState(false);
  useEffect(() => {ref.current.showModal();}, []);
  const close = () => ref.current.close();

  async function run(action, body) {
    setBusy(true);
    const result = await act(action, body);
    setBusy(false);
    if (result) close();
  }

  function submit(submitEvent) {
    submitEvent.preventDefault();
    const fields = Object.fromEntries(new FormData(submitEvent.currentTarget));
    const start = allDay ? 0 : minutes(fields.start);
    let end = allDay ? 1440 : minutes(fields.end);
    if (end < start) end += 1440;
    const body = {title: fields.title, event_date: fields.event_date, recurrence,
      repeat_until: recurrence === 'once' ? '' : fields.repeat_until || '', start_minute: start, end_minute: end};
    run(editing ? 'event-update' : 'event-add', editing ? {...body, id: event.id} : body);
  }

  return <dialog ref={ref} className="card event-dialog" aria-labelledby={titleId} onClose={onClose}>
    <form onSubmit={submit}>
      <div className="dialog-head">
        <h2 id={titleId}>{t(editing ? '編輯行程' : '新增行程')}</h2>
        <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={close}>✕</button>
      </div>
      <label>{t('行程名稱')}<input name="title" required maxLength={80} defaultValue={event?.title} autoFocus={!editing}/></label>
      <label>{t('行程日期')}<input name="event_date" type="date" required defaultValue={event?.event_date || date}/></label>
      <label className="switch-row"><span>{t('全天')}</span>
        <input type="checkbox" role="switch" className="switch" checked={allDay} onChange={change => setAllDay(change.target.checked)}/></label>
      {!allDay && <div className="time-range">
        <label>{t('開始時間')}<input name="start" type="time" required defaultValue={event && !allDay ? clock(event.start_minute) : '09:00'}/></label>
        <span aria-hidden="true">→</span>
        <label>{t('結束時間')}<input name="end" type="time" required defaultValue={event && !allDay ? clock(event.end_minute % 1440) : '10:00'}/></label>
      </div>}
      <label>{t('重複頻率')}<select name="recurrence" value={recurrence} onChange={change => setRecurrence(change.target.value)}>
        {Object.entries(RECURRENCES).map(([key, label]) => <option value={key} key={key}>{t(label)}</option>)}
      </select></label>
      {recurrence !== 'once' && <label>{t('重複截止日（選填）')}<input name="repeat_until" type="date" defaultValue={event?.repeat_until || ''}/></label>}
      <div className="dialog-actions">
        {editing && <button type="button" className="ghost danger" disabled={busy} onClick={() => {
          if (confirm(t('刪除行程或整個循環'))) run('event-remove', {id: event.id});
        }}>{t('刪除')}</button>}
        <button type="button" className="secondary" onClick={close}>{t('取消')}</button>
        <button disabled={busy}>{t('儲存行程')}</button>
      </div>
    </form>
  </dialog>;
}

export function Agenda({token, revision, act, t}) {
  const [week, setWeek] = useState(monday);
  const [dialog, setDialog] = useState(null);
  const {data, error} = useData(query('agenda', {week}), token, revision);
  function edit(id) {
    const event = data?.events.find(item => String(item.id) === String(id));
    if (event) setDialog({event});
  }
  return <section className="card"><WeekPicker {...{week, setWeek, t}}/>
    {error && <p role="alert">{t(error)}</p>}
    <button type="button" className="add-event" onClick={() => setDialog({})}>＋ {t('新增行程')}</button>
    <WeekGrid data={data?.days} onEvent={edit} {...{week, t}}/>
    {dialog && <EventDialog event={dialog.event} date={localDate() >= week && localDate() <= addDays(week, 6) ? localDate() : week} {...{act, t}} onClose={() => setDialog(null)}/>}
  </section>;
}

function courseRuns(slots) {
  const selected = new Set(slots.map(slot => String(slot).toLowerCase()));
  const runs = [];
  for (const [index, period] of periods.entries()) {
    if (!selected.has(period)) continue;
    const previous = runs.at(-1);
    if (previous?.end === index) previous.end = index + 1;
    else runs.push({start: index, end: index + 1});
  }
  return runs;
}

function courseRange(start, end) {
  return periodTimes[start].split('–')[0] + '–' + periodTimes[end - 1].split('–')[1];
}

function CourseRows({courses, action, t}) {
  return <ul className="entries">{courses.map(course => <li key={course.course_id}>
    <div><strong>{course.course_english_name && document.documentElement.lang !== 'zh-TW' ? course.course_english_name : course.course_name}</strong>
      <small>{[course.course_teacher_name, course.course_classroom].filter(Boolean).join(' · ')}</small>
      {days.flatMap(day => courseRuns(course.course_time?.[day] || []).map(({start, end}) =>
        <small key={day + start}>{t('星期' + day)} {courseRange(start, end)}</small>))}
    </div>
    {action && action(course)}
  </li>)}</ul>;
}

const courseTones = ['mint', 'blue', 'sand', 'lilac', 'rose'];

function courseTone(id) {
  let hash = 0;
  for (const character of String(id)) hash = Math.imul(hash, 31) + character.codePointAt(0);
  return courseTones[(hash >>> 0) % courseTones.length];
}

function TimetableGrid({courses, showWeekend, t}) {
  const visibleDays = showWeekend ? days : days.slice(0, 5);
  const weekdays = new Intl.DateTimeFormat(document.documentElement.lang, {weekday: 'short', timeZone: 'UTC'});
  const detailId = useId();
  const details = useRef(null);
  const [slot, setSlot] = useState(null);
  const scroller = useRef(null);
  const zoom = usePinchZoom(scroller);
  return <>
    <div className="timetable-scroll" ref={scroller}>
    <section className="timetable" aria-label={t('每週課表')} data-zoomed={zoom > 1.2 || undefined}
      style={{'--timetable-days': visibleDays.length, '--timetable-periods': periods.length, '--timetable-zoom': zoom}}>
      <div className="timetable-ruler" aria-hidden="true">
        <span className="timetable-day-heading"><span className="timetable-full-label">{t('節次')}</span></span>
        <div className="timetable-track">{periods.map((period, index) => <div className="timetable-tick" key={period}>
          {period}<small className="timetable-full-label">{periodTimes[index]}</small>
        </div>)}</div>
      </div>
      {visibleDays.map((day, index) => {
        const dayLabel = t('星期' + day);
        const blocks = timeLanes(courses.flatMap(course =>
          courseRuns(course.course_time?.[day] || []).map(run => ({...run, course}))));
        return <section className="timetable-day" aria-label={dayLabel} key={day}>
          <div className="timetable-day-heading" aria-hidden="true">
            <span className="timetable-full-label">{dayLabel}</span>
            <span className="timetable-short-day">{weekdays.format(Date.UTC(2024, 0, 1 + index))}</span>
          </div>
          <div className="timetable-track">{blocks.map(({course, start, end, lane, lanes}) => {
            const time = courseRange(start, end);
            const long = end - start > 1;
            return <div className="timetable-block" key={course.course_id + '-' + start}
              style={{gridRow: (start + 1) + ' / ' + (end + 1), insetInlineStart: (100 * lane / lanes) + '%', width: (100 / lanes) + '%'}}>
              <button type="button" className={'timetable-slot' + (long ? ' timetable-slot-long' : '')}
                data-tone={courseTone(course.course_id)} aria-haspopup="dialog"
                aria-label={course.course_name + ' · ' + dayLabel + ' · ' + time}
                onClick={() => {
                  setSlot({dayLabel, time, course});
                  details.current.showModal();
                }}>
                <span className="timetable-course-name">{course.course_name}</span>
                {long && course.course_classroom && <small className="timetable-classroom">{course.course_classroom}</small>}
              </button>
            </div>;
          })}</div>
        </section>;
      })}
    </section>
    </div>
    <dialog ref={details} className="card timetable-dialog" aria-labelledby={detailId}>
      <h3 id={detailId}>{slot && slot.dayLabel + ' · ' + slot.time}</h3>
      {slot && <CourseRows courses={[slot.course]} t={t}/>}
      <form method="dialog"><button autoFocus>{t('關閉')}</button></form>
    </dialog>
  </>;
}

export function Timetable({token, revision, act, courses, error, t}) {
  const [view, setView] = useState('mine');
  const [showWeekend, setShowWeekend] = useState(null);
  const [search, setSearch] = useState('');
  const saved = useData(token ? 'schedule' : '', token, revision);
  const results = useData(search.trim() && token ? query('courses', {q: search}) : '', token);
  const friends = useData(token ? 'friends' : '', token, revision);
  const [id, setId] = useState('');
  const friend = useData(view === 'friend' && id && query('friend-schedule', {id}), token, revision);
  const ownView = !!token && view === 'mine';
  const shown = token ? (ownView ? saved.data : friend.data) : courses;
  const errorText = token ? (ownView ? saved.error : friends.error || friend.error) : error;
  const weekendsVisible = showWeekend ?? Boolean(shown?.some(course =>
    days.slice(5).some(day => course.course_time?.[day]?.length)));
  return <section className={token ? 'card timetable-view' : 'stack timetable-view'}>
    <div className="timetable-toolbar">
      {token ? <div className="chips" role="group" aria-label={t('課表')}>
        <button aria-pressed={ownView} onClick={() => setView('mine')}>{t('我的課表')}</button>
        <button aria-pressed={!ownView} onClick={() => setView('friend')}>{t('好友課表')}</button>
      </div> : <h2>{t('每週課表')}</h2>}
      {Array.isArray(shown) && <label><input type="checkbox" checked={weekendsVisible}
        onChange={event => setShowWeekend(event.target.checked)}/> {t('顯示週末')}</label>}
    </div>
    {token && !ownView && <label className="timetable-friend-select">{t('好友課表')}
      <select value={id} onChange={event => setId(event.target.value)}>
        <option value="">{t('選擇好友')}</option>
        {(friends.data?.friends || []).map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
      </select>
    </label>}
    {errorText && <p role="alert">{t(errorText)}</p>}
    {shown === null && <p role="status">{t('這位好友尚未公開課表。')}</p>}
    {Array.isArray(shown) && <TimetableGrid courses={shown} showWeekend={weekendsVisible} t={t}/>}
    {ownView && <>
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
        <div className="weights-group" role="group" aria-labelledby="custom-days">
          <span className="weights-title" id="custom-days">{t('上課星期（選填）')}</span>{days.map(day => <details key={day}><summary>{t('星期' + day)}</summary>
          <div className="checks">{periods.map(period => <label key={period}><input type="checkbox" name={'period-' + day} value={period}/> {period}</label>)}</div>
        </details>)}</div>
        <button>{t('加入自訂課程')}</button>
      </form></details>
    </>}
    {shown?.length > 0 && <details><summary>{t('已選課程')}</summary>
      <CourseRows courses={shown} t={t} action={ownView && (course => <button className="secondary"
        onClick={() => act('course-remove', {id: course.course_id})}>{t('移除')}</button>)}/>
    </details>}
  </section>;
}

// emptyText 有給的時候，沒有可邀請的好友也保留「邀請好友」，展開後說明原因，不會整個消失
export function InviteForm({names, submit, t, emptyText}) {
  const entries = Object.entries(names || {});
  if (!entries.length) return emptyText ? <details><summary>{t('邀請好友')}</summary><p role="status">{t(emptyText)}</p></details> : null;
  return <details><summary>{t('邀請好友')}</summary><form onSubmit={event => {
    event.preventDefault(); submit(new FormData(event.currentTarget).getAll('friends'));
  }}><div className="checks">{entries.map(([id, name]) => <label key={id}><input type="checkbox" value={id} name="friends"/> {name?.name || name}</label>)}</div>
    <div><button>{t('送出邀請')}</button></div></form></details>;
}

export function CalendarGroups({token, revision, act, t}) {
  const [id, setId] = useState('');
  const [creating, setCreating] = useState(false);
  const [week, setWeek] = useState(monday);
  const groups = useData('groups', token, revision);
  const free = useData(id && query('availability', {id, week}), token, revision);
  const [joined, pending] = groups.data || [[], []];
  return <section className="card"><h2>{t('揪團')}</h2>
    {(groups.error || free.error) && <p role="alert">{t(groups.error || free.error)}</p>}
    <div className="chips" role="group" aria-label={t('揪團')}>
        {joined.map(group => <button
          aria-pressed={!creating && id === group.id} key={group.id} onClick={() => {
            setId(group.id);
            setCreating(false);
          }}>{group.name}</button>)}
      <button className="chip-add" type="button" aria-expanded={creating} onClick={() => setCreating(open => !open)}>
        {t('新增群組')}
      </button>
    </div>
    {creating && <form className="inline" onSubmit={async event => {
      event.preventDefault();
      const result = await act('group-create', {name: new FormData(event.currentTarget).get('name')});
      if (result) {
        setId(result.id);
        setCreating(false);
      }
    }}><input required maxLength={60} name="name" aria-label={t('群組名稱')} placeholder={t('群組名稱')}/><button>{t('建立群組')}</button></form>}
    {pending.map(group => <div className="row invite" key={group.id}><strong>{group.name}</strong>
      <button onClick={() => act('group-respond', {id: group.id, accept: true})}>{t('接受')}</button>
      <button className="secondary" onClick={() => act('group-respond', {id: group.id, accept: false})}>{t('婉拒')}</button>
    </div>)}
    {id && !creating && <><InviteForm names={free.data?.invitees} t={t} submit={ids => act('group-invite', {id, ids})}/>
      <WeekPicker {...{week, setWeek, t}}/>
      {free.data && <p role="status">{Object.values(free.data.members).join(' · ')}</p>}
      {Object.keys(free.data?.members || {}).length >= 2 ? <WeekGrid available data={free.data.days} {...{week, t}}/> : free.data && <p role="status">{t('至少兩位成員加入後才會顯示共同空檔。')}</p>}
    </>}
  </section>;
}
