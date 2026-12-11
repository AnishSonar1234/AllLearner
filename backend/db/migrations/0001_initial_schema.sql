-- ===========================================================================
-- AI Career Compass - initial schema for Neon / PostgreSQL
--
-- Neon is the application database. Supabase Auth remains the identity
-- provider, so `profiles.id` stores the Supabase auth user UUID. The two
-- services are separate databases, which is why there is no foreign key to
-- `auth.users` and no Supabase-specific RLS or signup trigger here.
--
-- Apply in the Neon SQL Editor, or with the *direct* (non-pooled) URL:
--   psql "$DATABASE_URL_UNPOOLED" -f 0001_initial_schema.sql
--
-- Safe to run more than once.
-- ===========================================================================

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------------
-- Helpers
-- ---------------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ---------------------------------------------------------------------------
-- Profiles (one row per Supabase Auth user)
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
  id uuid primary key,
  email text not null default '',
  full_name text not null default '',
  headline text not null default '',
  target_role text not null default '',
  location text not null default '',
  bio text not null default '',
  avatar_url text,
  skills jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.profiles is
  'Career profile keyed by the Supabase Auth user id (separate database, so no FK).';

drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at
before update on public.profiles
for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Resume analyses
-- ---------------------------------------------------------------------------
create table if not exists public.resumes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  filename text not null,
  content_type text not null default '',
  size_bytes integer not null default 0 check (size_bytes >= 0),
  extracted_text text not null default '',
  ats_score integer not null default 0 check (ats_score between 0 and 100),
  analysis jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists resumes_user_created_idx
  on public.resumes (user_id, created_at desc);

drop trigger if exists resumes_set_updated_at on public.resumes;
create trigger resumes_set_updated_at
before update on public.resumes
for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Learning roadmaps
-- ---------------------------------------------------------------------------
create table if not exists public.roadmaps (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  target_role text not null,
  summary text not null default '',
  items jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists roadmaps_user_updated_idx
  on public.roadmaps (user_id, updated_at desc);

drop trigger if exists roadmaps_set_updated_at on public.roadmaps;
create trigger roadmaps_set_updated_at
before update on public.roadmaps
for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Calendar events
-- ---------------------------------------------------------------------------
create table if not exists public.calendar_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  title text not null check (char_length(title) between 1 and 140),
  description text not null default '',
  event_date date not null,
  start_time time,
  end_time time,
  event_type text not null default 'learning'
    check (event_type in ('learning', 'interview', 'application', 'networking', 'other')),
  completed boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint calendar_events_time_order
    check (start_time is null or end_time is null or end_time >= start_time)
);

create index if not exists calendar_events_user_date_idx
  on public.calendar_events (user_id, event_date);

drop trigger if exists calendar_events_set_updated_at on public.calendar_events;
create trigger calendar_events_set_updated_at
before update on public.calendar_events
for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Profile provisioning
--
-- Supabase Auth lives in another database, so there is no signup trigger to
-- install here. The API creates the profile lazily on first access
-- (GET /profiles/me and every persistence endpoint use get_or_create_profile).
-- ---------------------------------------------------------------------------
