-- Product depth additions: original resume file storage and calendar reminders.

create table if not exists public.resume_files (
    resume_id uuid primary key references public.resumes (id) on delete cascade,
    filename text not null,
    content_type text not null default 'application/octet-stream',
    size_bytes integer not null check (size_bytes >= 0),
    content bytea not null,
    created_at timestamptz not null default now()
);

alter table public.calendar_events
    add column if not exists reminder_minutes integer;

alter table public.calendar_events
    drop constraint if exists calendar_events_reminder_non_negative;

alter table public.calendar_events
    add constraint calendar_events_reminder_non_negative
    check (reminder_minutes is null or reminder_minutes >= 0);
