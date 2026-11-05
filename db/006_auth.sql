-- Auth: every signed-up user gets a profiles row with role 'viewer'. Roles are raised by an admin
-- (Table Editor or: update profiles set role='analyst' where email='...').
-- Idempotent.

create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (user_id, email, role)
  values (new.id, new.email, 'viewer')
  on conflict (user_id) do update set email = excluded.email;
  return new;
end; $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- Backfill profiles for users that already exist
insert into public.profiles (user_id, email, role)
select id, email, 'viewer' from auth.users
on conflict (user_id) do nothing;

-- Admins can read and change every profile (role management from the app later)
drop policy if exists "admin manage profiles" on profiles;
create policy "admin manage profiles" on profiles for all
  using (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role = 'admin'))
  with check (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role = 'admin'));

-- Audit: role changes are logged
create or replace function public.log_role_change()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.role is distinct from old.role then
    insert into audit_log (actor, action, table_name, row_id, detail)
    values (auth.uid(), 'role_change', 'profiles', new.user_id::text,
            jsonb_build_object('from', old.role, 'to', new.role, 'email', new.email));
  end if;
  return new;
end; $$;
drop trigger if exists on_profile_role_change on profiles;
create trigger on_profile_role_change after update on profiles
  for each row execute procedure public.log_role_change();
