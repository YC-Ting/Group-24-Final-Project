-- 校園探索打卡與行事曆訂閱網址。
begin;

-- 每個帳號、每棟建築、每天最多一筆；經驗值與徽章都由這張表計算。
create table if not exists public.building_visits (
    profile_id uuid not null references public.profiles(id) on delete cascade,
    building text not null check (char_length(btrim(building)) between 1 and 80),
    visit_date date not null,
    created_at timestamptz not null default now(),
    primary key (profile_id, building, visit_date)
);

-- 手機行事曆訂閱網址裡的祕密代碼；換新代碼後舊網址立刻失效。
create table if not exists public.calendar_feeds (
    profile_id uuid primary key references public.profiles(id) on delete cascade,
    token text not null unique check (char_length(token) between 20 and 64),
    created_at timestamptz not null default now()
);

alter table public.building_visits enable row level security;
alter table public.calendar_feeds enable row level security;

-- 和其他資料表一樣，只有伺服器（service_role）能讀寫，瀏覽器端的 API 角色無權存取。
revoke all on public.building_visits, public.calendar_feeds from public, anon, authenticated;
grant select, insert on public.building_visits to service_role;
grant select, insert, update on public.calendar_feeds to service_role;

commit;
