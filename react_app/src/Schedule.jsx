import React, {useEffect, useId, useRef, useState} from 'react';
import {query, request, useData} from './api';
import usePinchZoom from './usePinchZoom';
import {Icon} from './art';
import {Fold} from './ui';
import {setDirection, useSwitchMotion} from './motion';

const days = ['一','二','三','四','五','六','日'];
const periods = ['1','2','3','4','n','5','6','7','8','9','a','b','c','d'];
// Same bell schedule as PERIOD_TIMES in services/schedules/schedule.py.
const periodTimes = [
  '08:00–08:50', '09:00–09:50', '10:10–11:00', '11:10–12:00', '12:10–13:00',
  '13:20–14:10', '14:20–15:10', '15:30–16:20', '16:30–17:20', '17:30–18:20',
  '18:30–19:20', '19:30–20:20', '20:30–21:20', '21:30–22:20',
];
const clock = value => [Math.floor(value / 60), value % 60].map(x => String(x).padStart(2, '0')).join(':');
// "09:30" → 570（從午夜起算的分鐘數），存行程時用
const minutes = value => value.split(':').map(Number).reduce((h, m) => h * 60 + m);
const localDate = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date());
const addDays = (value, delta) => new Date(Date.parse(value + 'T00:00:00Z') + delta * 86400000).toISOString().slice(0, 10);
export const monday = () => {
  const date = localDate();
  return addDays(date, -((new Date(date).getUTCDay() + 6) % 7));
};

// 星期列只有七分之一個畫面寬：中文用「一」，其他語言用 Mon、Sen 這類縮寫
const shortDay = (index, day, language) => language === 'zh-TW' ? day
  : new Intl.DateTimeFormat(language, {weekday: 'short', timeZone: 'UTC'}).format(Date.UTC(2024, 0, 1 + index));
const shortDate = value => value.slice(5).replace('-', '/');

// action：和日期同一列的主要動作（行程總覽的「新增行程」）
function WeekPicker({week, setWeek, t, action}) {
  const currentWeek = monday();
  return <div className={'week-picker' + (action ? ' has-action' : '')}>
    <button className="week-step" aria-label={t('上一週')} onClick={() => {setDirection(-1); setWeek(addDays(week, -7));}}>‹</button>
    <strong>{shortDate(week)} – {shortDate(addDays(week, 6))}</strong>
    <button className="week-step" aria-label={t('下一週')} onClick={() => {setDirection(1); setWeek(addDays(week, 7));}}>›</button>
    {action}
    {week !== currentWeek && <button className="secondary week-today" onClick={() => {setDirection(week < currentWeek ? 1 : -1); setWeek(currentWeek);}}>{t('回到今天')}</button>}
  </div>;
}

function WeekGrid({data, layout, fullLayout, week, t, available = false, onEvent, columns = [0, 1, 2, 3, 4, 5, 6]}) {
  const [full, setFull] = useState(false);
  const [info, setInfo] = useState(null);  // 點到課程或共同空檔時，彈窗顯示的內容
  const scroller = useRef(null);
  const zoom = usePinchZoom(scroller, {min: .5});  // 兩指可縮小到一半，一次看更多時段
  const grid = useRef(null);
  useSwitchMotion(grid, week + columns);
  const hour = 48 * zoom;          // 每小時的高度（px）
  const perMinute = hour / 60;
  const allDates = days.map((_, index) => addDays(week, index));
  const dates = columns.map(index => allDates[index]);
  const visible = full ? fullLayout : layout;
  const start = visible?.start ?? (available ? 480 : 420);
  const finish = visible?.finish ?? (available ? 1320 : 1380);
  const hours = (finish - start) / 60;
  return <>
    {available && <label><input type="checkbox" checked={full} onChange={event => setFull(event.target.checked)}/> {t('顯示全天時段')}</label>}
    <div className="grid-scroll" ref={scroller}><div className="week-grid" ref={grid} style={{'--zoom': zoom, '--days': dates.length}}>
      <div className="day-axis">GMT+8</div>
      {dates.map((date, i) => <div className={'day-heading' + (date === localDate() ? ' today' : '')} key={date}>{t('星期' + days[columns[i]])}<b>{date.slice(5).replace('-', '/')}</b></div>)}
      {!available && <><div className="day-axis">{t('全天')}</div>{dates.map(date => <div className="all-day" key={date}>
        {(data?.[date] || []).filter(block => block.start === 0 && block.end === 1440).map((block, i) => block.event_id && onEvent ?
          <button type="button" className={'all-day-event block-' + block.kind} key={i} onClick={() => onEvent(block.event_id)}>{block.title}</button> :
          <small className={'block-' + block.kind} key={i}>{block.title}</small>)}
      </div>)}</>}
      <div className="time-axis" style={{height: hours * hour}}>{Array.from({length: hours}, (_, i) => <span key={i}>{clock(start + i * 60)}</span>)}</div>
      {dates.map((date, dayIndex) => <div className="time-day" key={date} style={{height: hours * hour}}>
        {(visible?.days[date] || []).map((block, i) => {
            const title = available ? t('大家都有空') : block.title;
            // 自訂行程點了進入編輯；課程與共同空檔點了跳出資訊彈窗。格子上只放名稱，不放時間。
            const editable = !available && block.event_id && onEvent;
            const open = () => editable ? onEvent(block.event_id) : setInfo({...block, title, date, day: days[columns[dayIndex]], key: Date.now()});
            return <div tabIndex={0} role="button" aria-label={title}
              className={'time-block block-' + block.kind + (editable ? ' editable' : '')} key={i}
              onClick={open}
              onKeyDown={event => {if (event.key === 'Enter' || event.key === ' ') {event.preventDefault(); open();}}}
              style={{top: (block.start - start) * perMinute, height: (block.end - block.start) * perMinute, left: (100 * block.lane / block.lanes) + '%', width: (100 / block.lanes) + '%'}}>
              <b>{title}</b></div>;
          })}
      </div>)}
    </div></div>
    {info && <BlockInfo key={info.key} block={info} t={t} onClose={() => setInfo(null)}/>}
  </>;
}

// 點行事曆上的課程（或揪團的共同空檔）時顯示的資訊彈窗
function BlockInfo({block, t, onClose}) {
  const ref = useRef(null);
  useEffect(() => {ref.current.showModal();}, []);
  const close = () => {
    ref.current?.close();
    onClose();
  };
  const rows = [
    [t('日期'), t('星期' + block.day) + ' ' + block.date.slice(5).replace('-', '/')],
    [t('時間'), clock(block.start) + '–' + clock(block.end)],
    block.kind === 'course' && block.detail && [t('教室'), block.detail],
    block.kind === 'course' && [t('類型'), t('課程')],
  ].filter(Boolean);
  return <dialog ref={ref} className="card timetable-dialog block-info" aria-label={block.title}
    onClose={onClose} onClick={event => {if (event.target === ref.current) close();}}>
    <div className="dialog-head">
      <h2>{block.title}</h2>
      <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={close}><Icon name="close"/></button>
    </div>
    <dl className="info-list">{rows.map(([label, value]) => <React.Fragment key={label}><dt>{label}</dt><dd>{value}</dd></React.Fragment>)}</dl>
  </dialog>;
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
  // 有些瀏覽器關掉 dialog 時不會觸發 close 事件，外層就不知道視窗已關、下次按「新增行程」也打不開；
  // 所以按鈕關閉時直接通知外層。
  const closed = useRef(false);
  const finish = () => {
    if (closed.current) return;
    closed.current = true;
    onClose();
  };
  const close = () => {
    ref.current?.close();
    finish();
  };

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

  return <dialog ref={ref} className="card event-dialog" aria-labelledby={titleId} onClose={finish}>
    <form onSubmit={submit}>
      <div className="dialog-head">
        <h2 id={titleId}>{t(editing ? '編輯行程' : '新增行程')}</h2>
        <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={close}><Icon name="close"/></button>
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

// 週曆要看幾天：手機直式看 3 天最清楚，記在這台裝置上
const SPAN_KEY = 'nthu-friends-agenda-span';
const SPANS = [1, 3, 5, 7];
function savedSpan() {
  try {
    const value = Number(localStorage.getItem(SPAN_KEY));
    return SPANS.includes(value) ? value : (window.matchMedia('(max-width: 520px)').matches ? 3 : 7);
  } catch {
    return 7;
  }
}

function spanColumns(span, start) {
  if (span === 7) return [0, 1, 2, 3, 4, 5, 6];
  if (span === 5) return [0, 1, 2, 3, 4];
  const first = Math.max(0, Math.min(7 - span, start));
  return Array.from({length: span}, (_, index) => first + index);
}

export function Agenda({token, revision, act, t}) {
  const [week, setWeek] = useState(monday);
  const [span, setSpan] = useState(savedSpan);
  const todayIndex = (new Date(localDate()).getUTCDay() + 6) % 7;
  const [start, setStart] = useState(todayIndex);
  const thisWeek = week === monday();
  const columns = spanColumns(span, start);
  function chooseSpan(value) {
    setSpan(value);
    try {localStorage.setItem(SPAN_KEY, String(value));} catch { /* 存不了就只在這次使用 */ }
  }
  const [dialog, setDialog] = useState(null);
  const {data, error} = useData(query('agenda', {week, lang: t.language}), token, revision);
  // 每次打開都給新的 key，確保是全新的視窗（會重新 showModal）
  const open = value => setDialog({...value, key: Date.now()});
  function edit(id) {
    const event = data?.events.find(item => String(item.id) === String(id));
    if (event) open({event});
  }
  return <section className="card"><WeekPicker {...{week, setWeek, t}} action={
    <button type="button" className="add-event" onClick={() => open({})}>＋ {t('新增行程')}</button>}/>
    {error && <p role="alert">{t(error)}</p>}
    {span < 5 && <div className="day-strip" role="group" aria-label={t('從哪一天開始')}>
      {days.map((day, index) => <button type="button" key={day} aria-pressed={columns.includes(index)}
        className={index === todayIndex && thisWeek ? 'is-today' : undefined}
        aria-label={t('星期' + day) + ' ' + shortDate(addDays(week, index))}
        onClick={() => {setDirection(index - columns[0]); setStart(index);}}><span>{shortDay(index, day, t.language)}</span><small>{addDays(week, index).slice(8)}</small></button>)}
    </div>}
    <WeekGrid data={data?.days} layout={data?.layout} onEvent={edit} columns={columns} {...{week, t}}/>
    <div className="agenda-toolbar">
      <div className="segmented span-picker" role="group" aria-label={t('顯示天數')}>
        {SPANS.map(value => <button type="button" key={value} aria-pressed={value === span}
          onClick={() => chooseSpan(value)}>{t('{0} 天').replace('{0}', value)}</button>)}
      </div>
    </div>
    {dialog && <EventDialog key={dialog.key} event={dialog.event} date={localDate() >= week && localDate() <= addDays(week, 6) ? localDate() : week} {...{act, t}} onClose={() => setDialog(null)}/>}
  </section>;
}

// 匯入課表：貼上校務資訊系統「選課結果」或任何含科號的文字，先預覽再一次加入
function CourseImport({token, act, t}) {
  const [text, setText] = useState('');
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function check() {
    setBusy(true);
    setError('');
    try {
      setPreview(await request('course-import', token, {text, dry_run: true}));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }
  async function add() {
    setBusy(true);
    const result = await act('course-import', {text});
    setBusy(false);
    if (result) {
      setPreview(null);
      setText('');
    }
  }
  return <details className="course-import"><summary>{t('匯入課表')}</summary>
    <p className="hint">{t('到校務資訊系統的「選課結果」頁，全選複製後貼在下面；也可以只貼科號，例如 11510CS 135501，一行一個。')}</p>
    <textarea rows={5} value={text} onChange={event => {setText(event.target.value); setPreview(null);}}
      placeholder={'11510CS  135501\n11510MATH102001'} aria-label={t('貼上課表或科號')}/>
    <div className="actions">
      <button type="button" className="secondary" disabled={busy || !text.trim()} onClick={check}>{t(busy && !preview ? '辨識中…' : '找出課程')}</button>
      {preview?.new > 0 && <button type="button" disabled={busy} onClick={add}>{t('加入 {0} 門課').replace('{0}', preview.new)}</button>}
    </div>
    {error && <p role="alert">{t(error)}</p>}
    {preview && <div className="import-preview">
      {preview.courses.length ? <ul className="entries">{preview.courses.map(course => <li key={course.course_id}>
        <div><strong>{course.name}</strong><small>{course.course_id}{course.teacher ? ' · ' + course.teacher : ''}</small></div>
        <small className={course.added ? 'import-tag' : 'import-tag is-new'}>{t(course.added ? '已在課表' : '將加入')}</small>
      </li>)}</ul> : <p role="status">{t('沒有找到這學期的科號，請確認貼上的內容。')}</p>}
      {preview.unknown.length > 0 && <p className="hint">{t('找不到這些科號：{0}').replace('{0}', preview.unknown.join('、'))}</p>}
    </div>}
  </details>;
}

function CourseRows({courses, action, t}) {
  return <ul className="entries">{courses.map(course => <li key={course.course_id}>
    <div><strong>{course.display_name || course.course_name}</strong>
      <small>{[course.display_teacher ?? course.course_teacher_name, course.display_classroom ?? course.course_classroom].filter(Boolean).join(' · ')}</small>
      {course.display_times?.map(({day, start, time}) =>
        <small key={day + start}>{t('星期' + day)} {time}</small>)}
      {course.display_times && !course.display_times.length && <small>{t('學校尚未公布上課時間')}</small>}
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

export function TimetableGrid({courses, grid, showWeekend, t}) {
  const coursesById = new Map(courses.map(course => [course.course_id, course]));
  const visibleDays = showWeekend ? days : days.slice(0, 5);
  const weekdays = new Intl.DateTimeFormat(t.language || 'zh-TW', {weekday: 'short', timeZone: 'UTC'});
  const detailId = useId();
  const details = useRef(null);
  const [slot, setSlot] = useState(null);
  const scroller = useRef(null);
  const zoom = usePinchZoom(scroller, {min: .7});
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
        const blocks = grid[day];
        return <section className="timetable-day" aria-label={dayLabel} key={day}>
          <div className="timetable-day-heading" aria-hidden="true">
            <span className="timetable-full-label">{dayLabel}</span>
            <span className="timetable-short-day">{weekdays.format(Date.UTC(2024, 0, 1 + index))}</span>
          </div>
          <div className="timetable-track">{blocks.map(({course_id, start, end, lane, lanes, time}) => {
            const course = coursesById.get(course_id);
            const long = end - start > 1;
            return <div className="timetable-block" key={course.course_id + '-' + start}
              style={{gridRow: (start + 1) + ' / ' + (end + 1), insetInlineStart: (100 * lane / lanes) + '%', width: (100 / lanes) + '%'}}>
              <button type="button" className={'timetable-slot' + (long ? ' timetable-slot-long' : '')}
                data-tone={courseTone(course.course_id)} aria-haspopup="dialog"
                aria-label={(course.display_name || course.course_name) + ' · ' + dayLabel + ' · ' + time}
                onClick={() => {
                  setSlot({dayLabel, time, course});
                  details.current.showModal();
                }}>
                <span className="timetable-course-name">{course.display_name || course.course_name}</span>
                {long && course.course_classroom && <small className="timetable-classroom">{course.display_classroom ?? course.course_classroom}</small>}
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

export function Timetable({token, revision, act, timetable, error, t}) {
  const [view, setView] = useState('mine');
  const [showWeekend, setShowWeekend] = useState(null);
  const [search, setSearch] = useState('');
  const saved = useData(token ? query('schedule', {layout: 1, lang: t.language}) : '', token, revision);
  const results = useData(search.trim() && token ? query('courses', {q: search, layout: 1, lang: t.language}) : '', token);
  const friends = useData(token ? 'friends' : '', token, revision);
  const [id, setId] = useState('');
  const friend = useData(view === 'friend' && id && query('friend-schedule', {id, layout: 1, lang: t.language}), token, revision);
  const ownView = !!token && view === 'mine';
  const sharing = (friends.data?.friends || []).filter(person => person.share_schedule);
  // 學校沒公布時間的課（例如大一體育），讓使用者自己設定
  const [editing, setEditing] = useState('');
  const untimed = ownView ? (saved.data?.courses || []).filter(course => !course.display_times?.length) : [];
  const editingCourse = ownView && (saved.data?.courses || []).find(course => course.course_id === editing);
  const viewData = token ? (ownView ? saved.data : friend.data) : timetable;
  const shown = viewData?.courses;
  const errorText = token ? (ownView ? saved.error : friends.error || friend.error) : error;
  const weekendsVisible = showWeekend ?? Boolean(viewData?.has_weekend);
  return <section className={token ? 'card timetable-view' : 'stack timetable-view'}>
    <div className="timetable-toolbar">
      {token ? <div className="chips" role="group" aria-label={t('課表')}>
        <button aria-pressed={ownView} onClick={() => setView('mine')}>{t('我的課表')}</button>
        <button aria-pressed={!ownView} onClick={() => setView('friend')}>{t('好友課表')}</button>
      </div> : <h2>{t('每週課表')}</h2>}
      {Array.isArray(shown) && <label><input type="checkbox" checked={weekendsVisible}
        onChange={event => setShowWeekend(event.target.checked)}/> {t('顯示週末')}</label>}
    </div>
    {/* 只列出有公開課表的好友，橫排可左右滑動 */}
    {token && !ownView && <div className="friend-picker">
      {sharing.length > 0 && <div className="friend-scroll" role="group" aria-label={t('好友課表')}>
        {sharing.map(person => <button type="button" key={person.id} aria-pressed={person.id === id}
          onClick={() => setId(person.id)}>{person.name}</button>)}
      </div>}
      <p className="hint">{t(sharing.length ? '只會列出有公開課表的好友；找不到某位好友，代表他還沒開放分享。'
        : '目前沒有好友公開課表，等他們在個人檔案開放分享後就會出現在這裡。')}</p>
    </div>}
    {errorText && <p role="alert">{t(errorText)}</p>}
    {viewData === null && <p role="status">{t('這位好友尚未公開課表。')}</p>}
    {ownView && untimed.length > 0 && <p className="notice">{t('{0} 學校沒有公布上課時間，可以在下方「已選課程」自己設定。')
      .replace('{0}', untimed.map(course => course.display_name || course.course_name).join(' / '))}</p>}
    {Array.isArray(shown) && <TimetableGrid key={ownView ? 'mine' : id} courses={shown} grid={viewData.grid} showWeekend={weekendsVisible} t={t}/>}
    {ownView && (saved.data || saved.error) && <Fold title={t('新增課程')} defaultOpen={saved.data?.courses?.length === 0}>
      <CourseImport {...{token, act, t}}/>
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
    </Fold>}
    {shown?.length > 0 && <details><summary>{t('已選課程')}</summary>
      {ownView && <button type="button" className="secondary" onClick={() => act('course-clear', {})}>
        {t('清除全部所選課程')}
      </button>}
      <CourseRows courses={shown} t={t} action={ownView && (course => <div className="actions">
        {(!course.display_times?.length || course.time_set_by_user) && !course.course_id.startsWith('custom-') &&
          <button className="secondary" aria-expanded={editing === course.course_id}
            onClick={() => setEditing(editing === course.course_id ? '' : course.course_id)}>{t('設定時間')}</button>}
        <button className="secondary" onClick={() => act('course-remove', {id: course.course_id})}>{t('移除')}</button>
      </div>)}/>
      {editingCourse && <form className="stack course-time-form" key={editingCourse.course_id} onSubmit={async event => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const slots = Object.fromEntries(days.map(day => [day, data.getAll('period-' + day)]));
        if (await act('course-time', {id: editingCourse.course_id, room: data.get('room'), slots})) setEditing('');
      }}>
        <h3 className="section-title">{t('設定「{0}」的上課時間').replace('{0}', editingCourse.display_name || editingCourse.course_name)}</h3>
        <label>{t('教室（選填）')}<input name="room" defaultValue={editingCourse.course_classroom}/></label>
        <div className="weights-group" role="group" aria-label={t('上課星期')}>
          {days.map(day => <details key={day} open={Boolean(editingCourse.course_time?.[day]?.length)}><summary>{t('星期' + day)}</summary>
            <div className="checks">{periods.map(period => <label key={period}><input type="checkbox" name={'period-' + day} value={period}
              defaultChecked={editingCourse.course_time?.[day]?.includes(period)}/> {period}</label>)}</div>
          </details>)}
        </div>
        <div className="actions"><button>{t('儲存時間')}</button>
          <button type="button" className="secondary" onClick={() => setEditing('')}>{t('取消')}</button></div>
      </form>}
    </details>}
  </section>;
}

export function CalendarGroups({token, revision, act, t}) {
  const [id, setId] = useState('');
  const [creating, setCreating] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [week, setWeek] = useState(monday);
  const groups = useData('groups', token, revision);
  const [joined, pending] = groups.data || [[], []];
  const active = joined.some(group => group.id === id) ? id : joined[0]?.id || '';
  const current = joined.find(group => group.id === active);
  const showForm = creating || (groups.data && !joined.length);
  const free = useData(active && !showForm && query('availability', {id: active, week}), token, revision);
  const members = Object.entries(free.data?.members || {});
  const invited = Object.entries(free.data?.pending || {});
  const [renaming, setRenaming] = useState(false);
  const owner = Boolean(current?.is_owner);

  async function removeMember(member, name) {
    if (!confirm(t('確定要把「{0}」移出群組嗎？').replace('{0}', name))) return;
    await act('group-remove-member', {id: active, member});
  }
  const options = Object.entries(free.data?.invitees || {});

  async function remove() {
    const owner = current?.is_owner;
    const message = owner ? '確定要刪除「{0}」嗎？所有成員都會一起移除，無法復原。' : '確定要退出「{0}」嗎？';
    if (!confirm(t(message).replace('{0}', current?.name || ''))) return;
    if (await act('group-delete', {id: active})) setId('');
  }

  return <div className="stack">
    {groups.error && <p role="alert">{t(groups.error)}</p>}
    {/* 別人邀請我的揪團，獨立一區 */}
    {pending.length > 0 && <section className="card">
      <h2>{t('待回覆邀請')}</h2>
      <div>{pending.map(group => <div className="row invite" key={group.id}><strong>{group.name}</strong>
        <button onClick={() => act('group-respond', {id: group.id, accept: true})}>{t('接受')}</button>
        <button className="secondary" onClick={() => act('group-respond', {id: group.id, accept: false})}>{t('婉拒')}</button>
      </div>)}</div>
    </section>}

    {/* 每個揪團是一個分頁，右邊的「＋」建立新的揪團 */}
    <div className="folder">
      <div className="folder-tabs">
        <div className="folder-tab-list" role="tablist" aria-label={t('揪團')}>
          {joined.map(group => <button type="button" role="tab" key={group.id} aria-selected={!showForm && group.id === active}
            onClick={() => {setId(group.id); setCreating(false); setInviting(false);}}>{group.name}</button>)}
        </div>
        <button type="button" className="folder-add" aria-label={t('新增群組')} title={t('新增群組')}
          aria-pressed={Boolean(showForm)} onClick={() => setCreating(!creating)}>＋</button>
      </div>
      <section className="card folder-body" role={showForm ? undefined : 'tabpanel'}>
        {showForm ? <form className="inline" onSubmit={async event => {
          event.preventDefault();
          const form = event.currentTarget;
          const result = await act('group-create', {name: new FormData(form).get('name')});
          if (result) {setId(result.id); setCreating(false); form.reset();}
        }}><input required maxLength={60} name="name" aria-label={t('群組名稱')} placeholder={t('群組名稱')} autoFocus/>
          <button>{t('建立群組')}</button>
          {joined.length > 0 && <button type="button" className="secondary" onClick={() => setCreating(false)}>{t('取消')}</button>}
        </form> : <div className="stack" key={active}>
          {free.error && <p role="alert">{t(free.error)}</p>}
          <section className="ledger-section">
            <h3 className="section-title">{t('共同空檔')}</h3>
            <WeekPicker {...{week, setWeek, t}}/>
            {members.length >= 2 ? free.data && <WeekGrid available layout={free.data.layout} fullLayout={free.data.full_layout} {...{week, t}}/>
              : free.data && <p role="status">{t('至少兩位成員加入後才會顯示共同空檔。')}</p>}
          </section>

          {(free.data || free.error) && <Fold key={active} className="manage" title={t('成員與設定')} defaultOpen={members.length < 2}
            summary={t('{0} 人').replace('{0}', members.length)}>
          {owner && <div className="rename-row">
            {renaming ? <form className="inline" onSubmit={async event => {
              event.preventDefault();
              if (await act('group-rename', {id: active, name: new FormData(event.currentTarget).get('name')})) setRenaming(false);
            }}><input name="name" required maxLength={60} defaultValue={current.name} aria-label={t('群組名稱')} autoFocus/>
              <button>{t('儲存')}</button>
              <button type="button" className="secondary" onClick={() => setRenaming(false)}>{t('取消')}</button></form>
              : <button type="button" className="ghost" onClick={() => setRenaming(true)}>{t('修改名稱')}</button>}
          </div>}
          <section className="ledger-section">
            <h3 className="section-title">{t('成員')}</h3>
            <ul className="member-chips">
              {members.map(([key, name]) => <li key={key}>{name}
                {owner && key !== current.owner_id && <button type="button" className="chip-remove" aria-label={t('移除{0}').replace('{0}', name)}
                  onClick={() => removeMember(key, name)}>×</button>}</li>)}
              {invited.map(([key, name]) => <li key={key}>{name}<small>{t('尚未接受')}</small>
                {owner && <button type="button" className="chip-remove" aria-label={t('移除{0}').replace('{0}', name)}
                  onClick={() => removeMember(key, name)}>×</button>}</li>)}
            </ul>
            <button type="button" className="secondary" aria-expanded={inviting} onClick={() => setInviting(!inviting)}>
              {t('邀請好友')}</button>
            {inviting && (options.length ? <form onSubmit={async event => {
              event.preventDefault();
              if (await act('group-invite', {id: active, ids: new FormData(event.currentTarget).getAll('friends')})) setInviting(false);
            }}><div className="checks">{options.map(([key, friend]) => <label key={key}>
                <input type="checkbox" value={key} name="friends" disabled={friend.pending} defaultChecked={friend.pending}/>
                {' '}{friend.name}{friend.pending && <small>（{t('尚未接受')}）</small>}</label>)}</div>
              {options.some(([, friend]) => !friend.pending) && <div><button>{t('送出邀請')}</button></div>}
            </form> : <p role="status">{t('你的好友都已加入或受邀了。')}</p>)}
          </section>

          {current && <div><button type="button" className="secondary danger-text" onClick={remove}>
              {t(current.is_owner ? '刪除群組' : '退出群組')}</button></div>}
          </Fold>}
        </div>}
      </section>
    </div>
  </div>;
}
