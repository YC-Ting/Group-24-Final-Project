-- 好友 ID 全部改成系統配發的六位數字。
-- 好友關係記的是 profiles.id，不受影響；舊 ID 換掉後就不能再用來加好友。
-- 已經是六位數字的 ID 不動，所以重複執行也安全。
begin;

-- 換掉前的 ID 留一份，需要時可以查回來
create table if not exists public.friend_code_history (
    profile_id uuid primary key references public.profiles(id) on delete cascade,
    old_code text not null,
    replaced_at timestamptz not null default now()
);
alter table public.friend_code_history enable row level security;
revoke all on public.friend_code_history from public, anon, authenticated;

-- 配發期間不讓其他人新增或修改名片，避免同時配到同一組數字
lock table public.profiles in share row exclusive mode;

insert into public.friend_code_history (profile_id, old_code)
select id, friend_code from public.profiles
where friend_code is not null and friend_code !~ '^[1-9][0-9]{5}$'
on conflict (profile_id) do nothing;

do $$
declare
    person record;
    code text;
begin
    for person in
        select id from public.profiles
        where friend_code is null or friend_code !~ '^[1-9][0-9]{5}$'
    loop
        loop
            code := (100000 + floor(random() * 900000))::int::text;
            exit when not exists (select 1 from public.profiles where friend_code = code);
        end loop;
        update public.profiles set friend_code = code where id = person.id;
    end loop;
end $$;

commit;
