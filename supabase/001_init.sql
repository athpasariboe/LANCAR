-- DRAIN-EYE: database setup (fixes #1 and #2)
-- Run once in Supabase > SQL Editor > New query > paste > Run.
-- Safe to run again: every statement checks whether the object already exists.
--
-- Security model:
--   * A logged-in browser can only read its OWN row in `profiles`; a visitor who
--     is not logged in can read nothing (see "Table privileges" below).
--   * `reports` and the `report-photos` bucket have Row Level Security on and NO
--     policies, so only the backend (secret/service role key) can touch them.
--     The backend checks the user's login token and role before every action.
--   * Nobody can change their own role from the browser; roles are set by an
--     admin in SQL (see the end of this file).

-- ── Profiles: one row per user, holds the role ───────────────────────────────
create table if not exists public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  full_name   text,
  role        text not null default 'warga'
              check (role in ('warga', 'dlh_operator', 'dlh_manager')),
  created_at  timestamptz not null default now()
);

alter table public.profiles enable row level security;

drop policy if exists "profiles: read own row" on public.profiles;
create policy "profiles: read own row"
  on public.profiles for select
  to authenticated
  using (id = (select auth.uid()));
-- No insert/update/delete policies: rows are created by the trigger below and
-- roles are changed only by an admin.

-- New sign-up -> profile row with role 'warga'. The role is never taken from
-- sign-up data, so a user cannot register themselves as DLH.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name)
  values (new.id, new.raw_user_meta_data ->> 'full_name')
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Users who signed up before this script ran also get a profile.
insert into public.profiles (id, full_name)
select id, raw_user_meta_data ->> 'full_name' from auth.users
on conflict (id) do nothing;

-- ── Reports: one row per citizen photo ───────────────────────────────────────
-- No e-mail is stored: the reporter is identified only by user_id.
create table if not exists public.reports (
  id                   text primary key,                -- short code shown in the app, e.g. 'A1B2C3D4'
  user_id              uuid references auth.users (id) on delete set null,
  kelurahan            text not null,
  kecamatan            text not null,
  latitude             double precision not null check (latitude between -90 and 90),
  longitude            double precision not null check (longitude between -180 and 180),
  blockage_percentage  real not null check (blockage_percentage between 0 and 100),
  severity_class       text not null
                       check (severity_class in ('clear', 'partial', 'blocked', 'severely_blocked')),
  waste_type           text,
  confidence_score     real,
  risk_level           text not null check (risk_level in ('low', 'moderate', 'high', 'critical')),
  reporter_note        text check (char_length(reporter_note) <= 500),
  photo_path           text,                            -- object path in the 'report-photos' bucket
  status               text not null default 'pending' check (status in ('pending', 'handled')),
  created_at           timestamptz not null default now(),
  handled_at           timestamptz,
  handled_by           uuid references auth.users (id) on delete set null
);

create index if not exists reports_created_at_idx on public.reports (created_at desc);
create index if not exists reports_user_id_idx    on public.reports (user_id);
create index if not exists reports_kelurahan_idx  on public.reports (kelurahan);

alter table public.reports enable row level security;
-- Intentionally no policies: browser keys get nothing, the backend's secret key
-- bypasses RLS.

-- ── Photo storage: private bucket, max 5 MB, JPEG/PNG only ───────────────────
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('report-photos', 'report-photos', false, 5242880, array['image/jpeg', 'image/png'])
on conflict (id) do update
  set public = excluded.public,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;
-- No storage policies: only the backend can upload or read photos.

-- ── Table privileges ─────────────────────────────────────────────────────────
-- Newer Supabase projects do not grant table access automatically, so it is
-- spelled out here. RLS above still limits WHICH rows each role sees.
--   anon (not logged in)     : nothing
--   authenticated (browser)  : read profiles (RLS: own row only); no reports
--   service_role (backend)   : full access to both tables
revoke all on public.profiles from anon, authenticated;
revoke all on public.reports  from anon, authenticated;
grant usage on schema public to authenticated, service_role;
grant select on public.profiles to authenticated;
grant select, insert, update, delete on public.profiles to service_role;
grant select, insert, update, delete on public.reports  to service_role;

-- ── Giving DLH staff their role (run separately, edit the e-mail) ────────────
-- update public.profiles set role = 'dlh_manager'   -- or 'dlh_operator'
-- where id = (select id from auth.users where email = 'staff@example.com');
