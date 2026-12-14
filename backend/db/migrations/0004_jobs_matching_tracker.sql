-- Week 3: Jobs, Saved Jobs, Applications, and Job Match Results for Neon PostgreSQL.

-- ---------------------------------------------------------------------------
-- Jobs catalog & synced external feed listings
-- ---------------------------------------------------------------------------
create table if not exists public.jobs (
    id uuid primary key default gen_random_uuid(),
    source varchar(40) not null,
    external_id varchar(180) not null,
    title varchar(200) not null,
    company varchar(160) not null,
    company_details jsonb not null default '{}'::jsonb,
    location varchar(160) not null default '',
    work_mode varchar(20) not null default 'remote'
        constraint jobs_work_mode_check check (work_mode in ('remote', 'hybrid', 'onsite')),
    remote boolean not null default true,
    experience_level varchar(20) not null default 'mid'
        constraint jobs_experience_level_check check (experience_level in ('entry', 'mid', 'senior')),
    min_experience_years integer,
    max_experience_years integer,
    experience_requirements varchar(240) not null default '',
    education_requirement varchar(200) not null default '',
    employment_type varchar(40) not null default 'Full-time',
    category varchar(80) not null default 'Engineering',
    salary_range varchar(120) not null default '',
    salary_min integer,
    salary_max integer,
    salary_currency varchar(10) not null default 'USD',
    description text not null default '',
    responsibilities jsonb not null default '[]'::jsonb,
    required_skills jsonb not null default '[]'::jsonb,
    preferred_skills jsonb not null default '[]'::jsonb,
    apply_url varchar(1000),
    posted_at timestamptz not null default now(),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_jobs_source_external_id unique (source, external_id)
);

create index if not exists ix_jobs_source on public.jobs (source);
create index if not exists ix_jobs_title on public.jobs (title);
create index if not exists ix_jobs_company on public.jobs (company);
create index if not exists ix_jobs_location on public.jobs (location);
create index if not exists ix_jobs_work_mode on public.jobs (work_mode);
create index if not exists ix_jobs_experience_level on public.jobs (experience_level);
create index if not exists ix_jobs_posted_at on public.jobs (posted_at desc);
create index if not exists ix_jobs_source_posted_at on public.jobs (source, posted_at desc);
create index if not exists ix_jobs_work_mode_level on public.jobs (work_mode, experience_level);

drop trigger if exists jobs_set_updated_at on public.jobs;
create trigger jobs_set_updated_at
    before update on public.jobs
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Saved jobs per authenticated user
-- ---------------------------------------------------------------------------
create table if not exists public.saved_jobs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    job_id uuid not null references public.jobs (id) on delete cascade,
    notes text not null default '',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_saved_jobs_user_job unique (user_id, job_id)
);

create index if not exists ix_saved_jobs_user_id on public.saved_jobs (user_id);
create index if not exists ix_saved_jobs_job_id on public.saved_jobs (job_id);
create index if not exists ix_saved_jobs_user_created on public.saved_jobs (user_id, created_at desc);

drop trigger if exists saved_jobs_set_updated_at on public.saved_jobs;
create trigger saved_jobs_set_updated_at
    before update on public.saved_jobs
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Job application tracker per authenticated user
-- ---------------------------------------------------------------------------
create table if not exists public.applications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    job_id uuid not null references public.jobs (id) on delete cascade,
    status varchar(24) not null default 'applied'
        constraint applications_status_check
        check (status in ('saved', 'applied', 'interviewing', 'selected', 'rejected')),
    notes text not null default '',
    applied_at timestamptz,
    interview_date timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_applications_user_job unique (user_id, job_id)
);

create index if not exists ix_applications_user_id on public.applications (user_id);
create index if not exists ix_applications_job_id on public.applications (job_id);
create index if not exists ix_applications_status on public.applications (status);
create index if not exists ix_applications_user_status on public.applications (user_id, status);

drop trigger if exists applications_set_updated_at on public.applications;
create trigger applications_set_updated_at
    before update on public.applications
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Cached hybrid + AI job match results per user and job
-- ---------------------------------------------------------------------------
create table if not exists public.job_match_results (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    job_id uuid not null references public.jobs (id) on delete cascade,
    resume_id uuid references public.resumes (id) on delete set null,
    match_score integer not null default 0
        constraint job_match_results_score_range check (match_score between 0 and 100),
    skill_score integer not null default 0,
    semantic_score integer not null default 0,
    experience_score integer not null default 0,
    education_score integer not null default 0,
    matched_skills jsonb not null default '[]'::jsonb,
    missing_skills jsonb not null default '[]'::jsonb,
    experience_compatibility varchar(64) not null default '',
    education_compatibility varchar(64) not null default '',
    recommendation_explanation text not null default '',
    ai_analysis jsonb not null default '{}'::jsonb,
    ai_enhanced boolean not null default false,
    profile_fingerprint varchar(64) not null default '',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_job_match_results_user_job unique (user_id, job_id)
);

create index if not exists ix_job_match_results_user_id on public.job_match_results (user_id);
create index if not exists ix_job_match_results_job_id on public.job_match_results (job_id);
create index if not exists ix_job_match_results_user_score on public.job_match_results (user_id, match_score desc);

drop trigger if exists job_match_results_set_updated_at on public.job_match_results;
create trigger job_match_results_set_updated_at
    before update on public.job_match_results
    for each row execute function public.set_updated_at();
