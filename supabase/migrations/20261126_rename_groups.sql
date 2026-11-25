-- 揪團可以改名稱：伺服器需要更新 calendar_groups 的權限（成員的刪除權限已在 20261125 開放）。
begin;
grant update on public.calendar_groups to service_role;
commit;
