-- Week 5: AI Skill Gap Analyzer and Learning Planner tables for Neon PostgreSQL.
-- Preserves all existing Week 1-4 tables and relationships.

-- ---------------------------------------------------------------------------
-- Verified learning resource & course catalog
-- ---------------------------------------------------------------------------
create table if not exists public.courses (
    id uuid primary key default gen_random_uuid(),
    skill varchar(100) not null,
    title varchar(240) not null,
    provider varchar(120) not null default '',
    resource_type varchar(32) not null
        constraint courses_resource_type_check
        check (resource_type in ('docs', 'course', 'youtube', 'tutorial', 'project')),
    url varchar(1000) not null unique,
    difficulty varchar(24) not null default 'beginner'
        constraint courses_difficulty_check
        check (difficulty in ('beginner', 'intermediate', 'advanced')),
    estimated_hours integer not null default 4
        constraint courses_estimated_hours_check check (estimated_hours >= 1 and estimated_hours <= 200),
    is_free boolean not null default true,
    verified boolean not null default true,
    description text not null default '',
    tags jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists ix_courses_skill on public.courses (skill);
create index if not exists ix_courses_resource_type on public.courses (resource_type);
create index if not exists ix_courses_difficulty on public.courses (difficulty);

drop trigger if exists courses_set_updated_at on public.courses;
create trigger courses_set_updated_at
    before update on public.courses
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- User-confirmed and assessed skill proficiency records
-- ---------------------------------------------------------------------------
create table if not exists public.skill_assessments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    skill varchar(100) not null,
    proficiency varchar(24) not null default 'missing'
        constraint skill_assessments_proficiency_check
        check (proficiency in ('strong', 'intermediate', 'beginner', 'missing')),
    confidence_score integer not null default 0
        constraint skill_assessments_confidence_check check (confidence_score >= 0 and confidence_score <= 100),
    source varchar(32) not null default 'user_confirmed'
        constraint skill_assessments_source_check
        check (source in ('user_confirmed', 'assessment', 'roadmap_completed', 'profile_unverified')),
    evidence_notes text not null default '',
    user_confirmed boolean not null default false,
    last_assessed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_skill_assessments_user_skill unique (user_id, skill)
);

create index if not exists ix_skill_assessments_user_id on public.skill_assessments (user_id);
create index if not exists ix_skill_assessments_user_prof on public.skill_assessments (user_id, proficiency);

drop trigger if exists skill_assessments_set_updated_at on public.skill_assessments;
create trigger skill_assessments_set_updated_at
    before update on public.skill_assessments
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Personalized AI learning roadmaps (preserves legacy public.roadmaps table)
-- ---------------------------------------------------------------------------
create table if not exists public.learning_roadmaps (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    target_role varchar(120) not null,
    target_job_id uuid references public.jobs (id) on delete set null,
    title varchar(200) not null,
    summary text not null default '',
    hours_per_week integer not null default 6
        constraint learning_roadmaps_hours_check check (hours_per_week >= 1 and hours_per_week <= 40),
    duration_weeks integer not null default 6
        constraint learning_roadmaps_duration_check check (duration_weeks >= 1 and duration_weeks <= 24),
    career_priorities jsonb not null default '[]'::jsonb,
    ai_analysis jsonb not null default '{}'::jsonb,
    readiness_score integer not null default 0
        constraint learning_roadmaps_readiness_check check (readiness_score >= 0 and readiness_score <= 100),
    progress_pct integer not null default 0
        constraint learning_roadmaps_progress_check check (progress_pct >= 0 and progress_pct <= 100),
    generation_mode varchar(24) not null default 'deterministic',
    generation_model varchar(120),
    version integer not null default 1,
    is_active boolean not null default true,
    status varchar(24) not null default 'active'
        constraint learning_roadmaps_status_check check (status in ('active', 'completed', 'archived')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists ix_learning_roadmaps_user_id on public.learning_roadmaps (user_id);
create index if not exists ix_learning_roadmaps_user_active on public.learning_roadmaps (user_id, is_active, updated_at desc);

drop trigger if exists learning_roadmaps_set_updated_at on public.learning_roadmaps;
create trigger learning_roadmaps_set_updated_at
    before update on public.learning_roadmaps
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Weekly roadmap modules linked to a learning roadmap
-- ---------------------------------------------------------------------------
create table if not exists public.roadmap_modules (
    id uuid primary key default gen_random_uuid(),
    roadmap_id uuid not null references public.learning_roadmaps (id) on delete cascade,
    user_id uuid not null references public.profiles (id) on delete cascade,
    week_number integer not null default 1,
    order_index integer not null default 0,
    title varchar(200) not null,
    weekly_goal text not null default '',
    focus_skills jsonb not null default '[]'::jsonb,
    priority varchar(20) not null default 'medium'
        constraint roadmap_modules_priority_check check (priority in ('high', 'medium', 'low')),
    estimated_hours integer not null default 6,
    daily_tasks jsonb not null default '[]'::jsonb,
    practical_exercises jsonb not null default '[]'::jsonb,
    project_milestone text not null default '',
    course_ids jsonb not null default '[]'::jsonb,
    status varchar(24) not null default 'not_started'
        constraint roadmap_modules_status_check check (status in ('not_started', 'in_progress', 'completed')),
    progress_pct integer not null default 0
        constraint roadmap_modules_progress_check check (progress_pct >= 0 and progress_pct <= 100),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_roadmap_modules_order unique (roadmap_id, order_index)
);

create index if not exists ix_roadmap_modules_roadmap_id on public.roadmap_modules (roadmap_id);
create index if not exists ix_roadmap_modules_user_id on public.roadmap_modules (user_id);

drop trigger if exists roadmap_modules_set_updated_at on public.roadmap_modules;
create trigger roadmap_modules_set_updated_at
    before update on public.roadmap_modules
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Granular topic completion and progress tracking
-- ---------------------------------------------------------------------------
create table if not exists public.user_progress (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    roadmap_id uuid not null references public.learning_roadmaps (id) on delete cascade,
    module_id uuid not null references public.roadmap_modules (id) on delete cascade,
    topic_key varchar(160) not null,
    skill varchar(100) not null default '',
    status varchar(24) not null default 'not_started'
        constraint user_progress_status_check check (status in ('not_started', 'in_progress', 'completed')),
    hours_spent double precision not null default 0,
    notes text not null default '',
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_user_progress_user_mod_topic unique (user_id, module_id, topic_key)
);

create index if not exists ix_user_progress_user_id on public.user_progress (user_id);
create index if not exists ix_user_progress_roadmap_id on public.user_progress (roadmap_id);
create index if not exists ix_user_progress_module_id on public.user_progress (module_id);

drop trigger if exists user_progress_set_updated_at on public.user_progress;
create trigger user_progress_set_updated_at
    before update on public.user_progress
    for each row execute function public.set_updated_at();
