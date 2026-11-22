begin;

create table public.calendar_events (
    id uuid primary key default gen_random_uuid(),
    profile_id uuid not null references public.profiles(id) on delete cascade,
    title text not null check (char_length(btrim(title)) between 1 and 80),
    event_date date not null,
    start_minute smallint not null check (start_minute between 0 and 1439),
    end_minute smallint not null check (end_minute between 1 and 2879 and end_minute > start_minute and end_minute - start_minute <= 1440),
    recurrence text not null check (recurrence in ('once', 'daily', 'weekly', 'biweekly', 'monthly')),
    repeat_until date check (repeat_until >= event_date),
    check (recurrence <> 'once' or repeat_until is null)
);

create table public.calendar_groups (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references public.profiles(id) on delete cascade,
    name text not null check (char_length(btrim(name)) between 1 and 60),
    created_at timestamptz not null default now()
);

create table public.calendar_group_members (
    group_id uuid not null references public.calendar_groups(id) on delete cascade,
    profile_id uuid not null references public.profiles(id) on delete cascade,
    status text not null default 'pending' check (status in ('pending', 'accepted', 'declined')),
    primary key (group_id, profile_id)
);

create index calendar_events_profile_date on public.calendar_events(profile_id, event_date, id);
create index calendar_groups_owner on public.calendar_groups(owner_id, created_at desc);
create index calendar_group_members_profile on public.calendar_group_members(profile_id, status);

alter table public.calendar_events enable row level security;
alter table public.calendar_groups enable row level security;
alter table public.calendar_group_members enable row level security;

revoke all on public.calendar_events, public.calendar_groups, public.calendar_group_members from public, anon, authenticated;
grant select, insert, update, delete on public.calendar_events to service_role;
grant select, insert on public.calendar_groups to service_role;
grant select, insert, update on public.calendar_group_members to service_role;

commit;
