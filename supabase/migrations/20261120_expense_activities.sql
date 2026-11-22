begin;

create table if not exists public.expense_activities (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references public.profiles(id),
    name text not null check (char_length(btrim(name)) between 1 and 60),
    created_at timestamptz not null default now()
);

create table if not exists public.expense_members (
    activity_id uuid not null references public.expense_activities(id),
    profile_id uuid not null references public.profiles(id),
    status text not null default 'pending' check (status in ('pending', 'accepted', 'declined')),
    primary key (activity_id, profile_id)
);

create table if not exists public.expense_entries (
    id uuid primary key default gen_random_uuid(),
    activity_id uuid not null references public.expense_activities(id),
    created_by uuid not null references public.profiles(id),
    payer_id uuid not null references public.profiles(id),
    title text not null check (char_length(btrim(title)) between 1 and 60),
    amount_cents bigint not null check (amount_cents between 1 and 100000000),
    weights jsonb not null check (jsonb_typeof(weights) = 'object' and weights <> '{}'::jsonb),
    occurred_on date not null,
    note text not null default '' check (char_length(note) <= 300),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    voided_at timestamptz
);

create index if not exists expense_activities_owner on public.expense_activities(owner_id, created_at desc);
create index if not exists expense_members_profile on public.expense_members(profile_id, status);
create index if not exists expense_entries_activity on public.expense_entries(activity_id, occurred_on desc)
    where voided_at is null;

alter table public.expense_activities enable row level security;
alter table public.expense_members enable row level security;
alter table public.expense_entries enable row level security;

-- The Streamlit server authorizes operations against the signed-in profile.
-- Browser-facing Supabase API roles have no access to these tables.
revoke all on public.expense_activities, public.expense_members, public.expense_entries
    from public, anon, authenticated;
grant select, insert, update on public.expense_activities, public.expense_members, public.expense_entries
    to service_role;

commit;
