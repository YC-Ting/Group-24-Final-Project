// 本機預覽用：假裝已登入並回傳假資料，不需要 Google 帳號或後端資料庫。
// 開 http://localhost:5173/mock.html（加 ?guest 看登入頁）。正式建置不會包含這個檔案。
const loggedIn = !location.search.includes('guest');
const session = {
  access_token: 'mock', refresh_token: 'mock', token_type: 'bearer', expires_in: 36000,
  expires_at: Math.floor(Date.now() / 1000) + 36000,
  user: {id: 'u1', aud: 'authenticated', role: 'authenticated', email: 'mock@example.com', app_metadata: {}, user_metadata: {}, created_at: new Date().toISOString()},
};
if (loggedIn) localStorage.setItem('sb-mock-auth-token', JSON.stringify(session));
else localStorage.removeItem('sb-mock-auth-token');

const today = new Date();
const monday = new Date(today); monday.setDate(today.getDate() - ((today.getDay() + 6) % 7));
const day = n => {const d = new Date(monday); d.setDate(monday.getDate() + n); return d.toISOString().slice(0, 10);};
const courses = [
  {course_id: 'c1', course_name: '微積分', course_classroom: '綜二 101', course_teacher_name: '王老師', course_time: {'一': ['3', '4'], '三': ['3']}},
  {course_id: 'c2', course_name: '程式設計', course_classroom: '資電 326', course_teacher_name: '陳老師', course_time: {'二': ['6', '7', '8']}},
  {course_id: 'c3', course_name: '普通物理', course_classroom: '物理館 101', course_teacher_name: '林老師', course_time: {'四': ['1', '2'], '五': ['5', '6']}},
  {course_id: 'c4', course_name: '英文寫作', course_classroom: '人社 C310', course_teacher_name: 'Smith', course_time: {'三': ['7', '8']}},
];
const fixtures = {
  config: {url: 'https://mock.supabase.co', key: 'sb_publishable_mock'},
  profile: {name: '小明', profile: {id: 'p1', name: '小明', department: '資訊工程學系', friend_code: 'ming', preferred_language: 'zh-TW', share_schedule: true, avatar: null}},
  map: {people: [
    {id: 'f1', name: '小華', activity: '正在上資料結構課', lat: 24.7955, lon: 120.9925, is_me: false, avatar: null, building: null},
    {id: 'f2', name: 'Amy', activity: '在偷卷', age: 900, lat: 24.7945, lon: 120.9945, is_me: false, avatar: null},
    {id: 'f4', name: '阿凱', activity: '在線', age: 15000, lat: 24.7935, lon: 120.9915, is_me: false, avatar: null},
  ], bikes: [], bus_trips: [], bus_stops: [], server_time_ms: Date.now()},
  friends: {friends: [{id: 'f1', name: '小華', department: '電機工程學系', share_schedule: true}, {id: 'f2', name: 'Amy', department: '外國語文學系', share_schedule: true}, {id: 'f4', name: '阿凱', department: '動力機械工程學系'}],
    incoming: [{id: 'f3', name: '阿傑'}], outgoing: 1},
  schedule: {"courses": [{"course_id": "d1", "course_name": "離散數學", "course_classroom": "DELTA台達108", "course_teacher_name": "", "course_credits": "3", "course_time": {"一": ["3", "4"], "三": ["2"]}, "display_times": [{"day": "一", "start": 2, "time": "10:10–12:00"}, {"day": "三", "start": 1, "time": "09:00–09:50"}]}, {"course_id": "p1", "course_name": "計算機程式設計一", "course_classroom": "DELTA台達107", "course_teacher_name": "", "course_credits": "3", "course_time": {"一": ["7", "8"], "四": ["6"]}, "display_times": [{"day": "一", "start": 7, "time": "15:30–17:20"}, {"day": "四", "start": 6, "time": "14:20–15:10"}]}, {"course_id": "11510PE  111001", "course_name": "大一體育", "course_classroom": "", "course_teacher_name": "梁嘉文", "course_credits": "0", "course_time": {}, "display_times": []}], "grid": {"一": [{"start": 2, "end": 4, "course_id": "d1", "lane": 0, "lanes": 1, "time": "10:10–12:00"}, {"start": 7, "end": 9, "course_id": "p1", "lane": 0, "lanes": 1, "time": "15:30–17:20"}], "二": [], "三": [{"start": 1, "end": 2, "course_id": "d1", "lane": 0, "lanes": 1, "time": "09:00–09:50"}], "四": [{"start": 6, "end": 7, "course_id": "p1", "lane": 0, "lanes": 1, "time": "14:20–15:10"}], "五": [], "六": [], "日": []}, "has_weekend": false},
  agenda: {days: {[day(0)]: [{start: 600, end: 720, kind: 'course', title: '微積分', detail: '綜二 101'}],
    [day(2)]: [{start: 840, end: 960, kind: 'once', title: '社團會議', event_id: 'e1'}], [day(4)]: [{start: 1140, end: 1260, kind: 'recurring', title: '羽球', event_id: 'e2'}]},
    events: [{id: 'e1', title: '社團會議', event_date: day(2), start_minute: 840, end_minute: 960, recurrence: 'once', repeat_until: null},
      {id: 'e2', title: '羽球', event_date: day(4), start_minute: 1140, end_minute: 1260, recurrence: 'weekly', repeat_until: null}]},
  // 伺服器現在會算好版面（layout），預覽也照同樣格式給

  groups: [[{id: 'g1', name: '期末專題', owner_id: 'p1', is_owner: true}, {id: 'g2', name: '週末出遊', owner_id: 'f1', is_owner: false}], [{id: 'g3', name: '讀書會'}]],
  availability: {members: {p1: '小明', f1: '小華'}, pending: {f4: '阿凱'}, invitees: {f2: {name: 'Amy', pending: false}, f4: {name: '阿凱', pending: true}}, days: {}, layout: null, full_layout: null},
  activities: [[{id: 'a1', name: '墾丁畢旅'}, {id: 'a3', name: '期末聚餐'}, {id: 'a5', name: '社團迎新', archived_at: '2026-11-01T00:00:00Z'}], [{id: 'a2', name: '火鍋聚餐'}]],
  ledger: {activity: {name: '墾丁畢旅', archived_at: null}, is_owner: true, invitees: {f4: '阿凱'},
    people: {p1: {name: '小明'}, f1: {name: '小華'}, f2: {name: 'Amy'}, g1: {id: 'g1', name: '小美', guest: true}},
    entries: [{id: 'x1', title: '民宿', amount_cents: 360000, occurred_on: day(1), payer_id: 'p1', note: '', editable: true, weights: {p1: 1, f1: 1, f2: 1, g1: 1}},
      {id: 'x2', title: '租機車', amount_cents: 120000, occurred_on: day(2), payer_id: 'g1', note: '兩台', editable: false, weights: {p1: 1, f1: 1, f2: 1, g1: 1}}],
    completed: [{id: 't1', sender: 'f1', recipient: 'p1', cents: 120000, entry: {id: 't1', editable: true, updated_at: 'x'}}],
    balances: {p1: 150000, f1: 0, f2: -120000, g1: -30000},
    settlement: {transfers: [{sender: 'f2', recipient: 'p1', cents: 120000}, {sender: 'g1', recipient: 'p1', cents: 30000}], is_minimum: true}},
  transport: {bikes: [{uid: 'b1', name: '清華大學(大草坪)', can_rent: 8, can_return: 12}, {uid: 'b2', name: '清華大學(女生宿舍)', can_rent: 2, can_return: 18}],
    campus: {"北校門口": [{"route": "校園公車", "line": "紅線", "time": "09:05", "wait": 5, "wait_text": "5 分鐘後"}, {"route": "校園公車", "line": "綠線", "time": "09:15", "wait": 15, "wait_text": "15 分鐘後"}, {"route": "校園公車", "line": "紅線", "time": "09:25", "wait": 25, "wait_text": "25 分鐘後"}], "綜二館": [{"route": "校園公車", "line": "綠線", "time": "09:25", "wait": 25, "wait_text": "25 分鐘後"}, {"route": "校園公車", "line": "綠線", "time": "09:35", "wait": 35, "wait_text": "35 分鐘後"}, {"route": "校園公車", "line": "綠線", "time": "09:40", "wait": 40, "wait_text": "40 分鐘後"}], "楓林小徑": [], "奕園停車場": [], "南門停車場": [], "台積館": [{"route": "校園公車", "line": "紅線", "time": "09:02", "wait": 2, "wait_text": "2 分鐘後"}, {"route": "校園公車", "line": "綠線", "time": "09:07", "wait": 7, "wait_text": "7 分鐘後"}, {"route": "校園公車", "line": "紅線", "time": "09:12", "wait": 12, "wait_text": "12 分鐘後"}], "人社院": []}, shuttle: {"往南大校區": [{"route": "一台積館", "line": "1 號線・經台積館", "time": "09:30", "wait": 30, "wait_text": "30 分鐘後", "paid": false}, {"route": "二教育大樓", "line": "2 號線・經教育大樓", "time": "09:45", "wait": 45, "wait_text": "45 分鐘後", "paid": false}, {"route": "一台積館", "line": "1 號線・經台積館", "time": "09:55", "wait": 55, "wait_text": "55 分鐘後", "paid": false}], "往校本部": [{"route": "二教育大樓", "line": "2 號線・經教育大樓", "time": "09:25", "wait": 25, "wait_text": "25 分鐘後", "paid": false}, {"route": "一台積館", "line": "1 號線・經台積館", "time": "09:40", "wait": 40, "wait_text": "40 分鐘後", "paid": false}, {"route": "一台積館", "line": "1 號線・經台積館", "time": "09:50", "wait": 50, "wait_text": "50 分鐘後", "paid": false}]}, city: {}, expired: false},
};

fixtures.agenda.layout = {start: 420, finish: 1380, days: Object.fromEntries(Object.entries(fixtures.agenda.days).map(([d, blocks]) => [d, blocks.map(b => ({...b, lane: 0, lanes: 1}))]))};
// 加 ?newuser 預覽還沒建立名片的新帳號
if (location.search.includes('newuser')) fixtures.profile = {name: '小明', profile: null};
const realFetch = window.fetch.bind(window);
window.fetch = async (input, init) => {
  const url = new URL(typeof input === 'string' ? input : input.url, location.href);
  if (url.pathname.startsWith('/api/')) {
    const action = url.pathname.slice(5);
    await new Promise(resolve => setTimeout(resolve, 120));
    return new Response(JSON.stringify(action in fixtures ? fixtures[action] : {ok: true}), {headers: {'Content-Type': 'application/json'}});
  }
  if (url.hostname === 'mock.supabase.co') return new Response('{}', {headers: {'Content-Type': 'application/json'}});
  return realFetch(input, init);
};

await import('./main.jsx');
