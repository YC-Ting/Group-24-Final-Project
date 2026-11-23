-- 分帳：轉帳標記完成、活動封存、沒有帳號的成員。
begin;

-- 全部轉帳完成後，活動可以封存（再開啟就清回 null）。
alter table public.expense_activities add column if not exists archived_at timestamptz;

-- 沒有帳號的成員，只屬於單一活動。
create table if not exists public.expense_guests (
    id uuid primary key default gen_random_uuid(),
    activity_id uuid not null references public.expense_activities(id),
    name text not null check (char_length(btrim(name)) between 1 and 20),
    created_by uuid not null references public.profiles(id),
    created_at timestamptz not null default now()
);
create index if not exists expense_guests_activity on public.expense_guests(activity_id, created_at);

-- 付款人也可能是沒有帳號的成員，改由伺服器確認付款人屬於這個活動。
alter table public.expense_entries drop constraint if exists expense_entries_payer_id_fkey;

-- 標記完成的轉帳以一筆 transfer 紀錄保存：付款人是匯款的人，權重只有收款人。
alter table public.expense_entries add column if not exists kind text not null default 'expense'
    check (kind in ('expense', 'transfer'));

alter table public.expense_guests enable row level security;
revoke all on public.expense_guests from public, anon, authenticated;
grant select, insert, update on public.expense_guests to service_role;

commit;
