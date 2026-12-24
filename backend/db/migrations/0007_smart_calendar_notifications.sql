-- Week 6: Smart Calendar, AI Timetable, Study Sessions, Preferences & Notifications.
-- Safe to run more than once. Preserves all existing Week 1-5 tables and data.

-- ---------------------------------------------------------------------------
-- Extend calendar_events with Week 6 scheduling metadata
-- ---------------------------------------------------------------------------
alter table public.calendar_events
    add column if not exists priority varchar(16) not null default 'medium',
    add column if not exists source varchar(24) not null default 'manual',
    add column if not exists roadmap_id uuid references public.learning_roadmaps (id) on delete set null,
    add column if not exists module_id uuid references public.roadmap_modules (id) on delete set null,
    add column if not exists skill varchar(100) not null default '',
    add column if not exists timezone varchar(64) not null default 'UTC',
    add column if not exists is_locked boolean not null default false,
    add column if not exists status varchar(20) not null default 'scheduled';

alter table public.calendar_events
    drop constraint if exists calendar_events_priority_check;
alter table public.calendar_events
    add constraint calendar_events_priority_check
    check (priority in ('high', 'medium', 'low'));

alter table public.calendar_events
    drop constraint if exists calendar_events_source_check;
alter table public.calendar_events
    add constraint calendar_events_source_check
    check (source in ('manual', 'ai_timetable', 'roadmap', 'interview'));

alter table public.calendar_events
    drop constraint if exists calendar_events_status_check;
alter table public.calendar_events
    add constraint calendar_events_status_check
    check (status in ('scheduled', 'completed', 'missed', 'rescheduled'));

create index if not exists ix_calendar_events_roadmap_id
    on public.calendar_events (roadmap_id);

create index if not exists ix_calendar_events_user_date_status
    on public.calendar_events (user_id, event_date, status);

-- Backfill status for already-completed events
update public.calendar_events
set status = 'completed'
where completed = true and status = 'scheduled';

-- ---------------------------------------------------------------------------
-- User study & scheduling preferences
-- ---------------------------------------------------------------------------
create table if not exists public.user_preferences (
    user_id uuid primary key references public.profiles (id) on delete cascade,
    timezone varchar(64) not null default 'UTC',
    daily_study_hours double precision not null default 2.0
        constraint user_preferences_daily_hours_check
        check (daily_study_hours >= 0.5 and daily_study_hours <= 16),
    weekly_study_hours integer not null default 10
        constraint user_preferences_weekly_hours_check
        check (weekly_study_hours >= 1 and weekly_study_hours <= 80),
    preferred_study_days jsonb not null default '["mon","tue","wed","thu","fri","sat"]'::jsonb,
    preferred_start_time time not null default '18:00',
    preferred_end_time time not null default '21:00',
    session_duration_minutes integer not null default 60
        constraint user_preferences_session_dur_check
        check (session_duration_minutes >= 15 and session_duration_minutes <= 240),
    break_duration_minutes integer not null default 15
        constraint user_preferences_break_dur_check
        check (break_duration_minutes >= 0 and break_duration_minutes <= 60),
    default_reminder_minutes integer not null default 30
        constraint user_preferences_reminder_check
        check (default_reminder_minutes >= 0 and default_reminder_minutes <= 10080),
    email_notifications boolean not null default true,
    in_app_notifications boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

drop trigger if exists user_preferences_set_updated_at on public.user_preferences;
create trigger user_preferences_set_updated_at
    before update on public.user_preferences
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Study sessions (linked to calendar events & learning roadmap modules)
-- ---------------------------------------------------------------------------
create table if not exists public.study_sessions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    calendar_event_id uuid references public.calendar_events (id) on delete set null,
    roadmap_id uuid references public.learning_roadmaps (id) on delete set null,
    module_id uuid references public.roadmap_modules (id) on delete set null,
    topic_key varchar(160),
    title varchar(160) not null,
    skill varchar(100) not null default '',
    priority varchar(16) not null default 'medium'
        constraint study_sessions_priority_check
        check (priority in ('high', 'medium', 'low')),
    session_date date not null,
    start_time time not null,
    end_time time not null,
    timezone varchar(64) not null default 'UTC',
    planned_minutes integer not null default 60
        constraint study_sessions_planned_min_check
        check (planned_minutes >= 15 and planned_minutes <= 480),
    actual_minutes integer not null default 0
        constraint study_sessions_actual_min_check
        check (actual_minutes >= 0 and actual_minutes <= 720),
    status varchar(20) not null default 'scheduled'
        constraint study_sessions_status_check
        check (status in ('scheduled', 'completed', 'missed', 'rescheduled', 'cancelled')),
    source varchar(24) not null default 'manual'
        constraint study_sessions_source_check
        check (source in ('manual', 'ai_timetable', 'roadmap')),
    notes text not null default '',
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint study_sessions_time_order_check check (end_time > start_time)
);

create index if not exists ix_study_sessions_user_id on public.study_sessions (user_id);
create index if not exists ix_study_sessions_calendar_event_id on public.study_sessions (calendar_event_id);
create index if not exists ix_study_sessions_roadmap_id on public.study_sessions (roadmap_id);
create index if not exists ix_study_sessions_user_date on public.study_sessions (user_id, session_date);
create index if not exists ix_study_sessions_user_status_date on public.study_sessions (user_id, status, session_date);

drop trigger if exists study_sessions_set_updated_at on public.study_sessions;
create trigger study_sessions_set_updated_at
    before update on public.study_sessions
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- In-app notifications
-- ---------------------------------------------------------------------------
create table if not exists public.notifications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    notification_type varchar(32) not null
        constraint notifications_type_check
        check (notification_type in ('upcoming_task', 'missed_deadline', 'learning_milestone', 'application_update', 'system')),
    severity varchar(16) not null default 'info'
        constraint notifications_severity_check
        check (severity in ('info', 'success', 'warning', 'error')),
    title varchar(160) not null,
    message text not null default '',
    action_url varchar(255),
    dedupe_key varchar(160),
    metadata_json jsonb not null default '{}'::jsonb,
    is_read boolean not null default false,
    read_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_notifications_user_dedupe unique (user_id, dedupe_key)
);

create index if not exists ix_notifications_user_id on public.notifications (user_id);
create index if not exists ix_notifications_user_read_created
    on public.notifications (user_id, is_read, created_at desc);

drop trigger if exists notifications_set_updated_at on public.notifications;
create trigger notifications_set_updated_at
    before update on public.notifications
    for each row execute function public.set_updated_at();
