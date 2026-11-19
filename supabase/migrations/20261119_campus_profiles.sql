begin;

alter table public.profiles
    alter column friend_code type text,
    add column if not exists department text,
    add column if not exists avatar text,
    add column if not exists share_schedule boolean not null default false;

-- Retain the existing codes, but prevent collisions even if their casing differs.
create unique index if not exists profiles_friend_code_case_insensitive
    on public.profiles (upper(friend_code));

create unique index if not exists friendships_pair_unique
    on public.friendships (user_id, friend_id);

create index if not exists friendships_incoming
    on public.friendships (friend_id);

commit;
