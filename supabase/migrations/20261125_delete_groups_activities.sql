-- 揪團與分帳活動可以刪除：建立者刪掉整個群組／活動（連同成員、行程、支出與無帳號成員）。
begin;
grant delete on public.calendar_groups, public.calendar_group_members to service_role;
grant delete on public.expense_activities, public.expense_members, public.expense_entries,
    public.expense_guests to service_role;
commit;
