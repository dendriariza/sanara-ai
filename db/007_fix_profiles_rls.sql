-- Fix: the "admin manage profiles" policy in 006 queried profiles from inside a profiles policy
-- (infinite recursion -> role lookups fail -> everyone treated as viewer).
-- app_role() reads the caller's role with security definer, bypassing RLS, so policies can use it safely.
-- Idempotent.

create or replace function public.app_role()
returns text language sql stable security definer set search_path = public as $$
  select role from public.profiles where user_id = auth.uid()
$$;
revoke all on function public.app_role() from public;
grant execute on function public.app_role() to anon, authenticated;

drop policy if exists "admin manage profiles" on profiles;
create policy "admin manage profiles" on profiles for all
  using (public.app_role() = 'admin')
  with check (public.app_role() = 'admin');

-- Check: should return your email with role admin
select email, role from profiles order by created_at;
