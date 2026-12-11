-- 好友之間打招呼。
begin;

create table if not exists public.pokes (
    id uuid primary key default gen_random_uuid(),
    from_id uuid not null references public.profiles(id) on delete cascade,
    to_id uuid not null references public.profiles(id) on delete cascade,
    created_at timestamptz not null default now(),
    seen_at timestamptz,
    check (from_id <> to_id)
);

create index if not exists pokes_inbox on public.pokes(to_id, created_at) where seen_at is null;
create index if not exists pokes_sent on public.pokes(from_id, to_id, created_at desc);

alter table public.pokes enable row level security;
revoke all on public.pokes from public, anon, authenticated;
grant select, insert, update on public.pokes to service_role;

commit;
