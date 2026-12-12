-- First-party authentication: accounts, password hashes and reset tokens.

create table if not exists public.users (
    id uuid primary key default gen_random_uuid(),
    email varchar(320) not null,
    password_hash varchar(255) not null,
    full_name varchar(120) not null default '',
    is_active boolean not null default true,
    last_sign_in_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create unique index if not exists ix_users_email on public.users (email);

drop trigger if exists users_set_updated_at on public.users;
create trigger users_set_updated_at
    before update on public.users
    for each row
    execute function public.set_updated_at();

create table if not exists public.password_reset_tokens (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users (id) on delete cascade,
    token_hash varchar(64) not null,
    expires_at timestamptz not null,
    used_at timestamptz,
    created_at timestamptz not null default now()
);

create unique index if not exists ix_password_reset_tokens_token_hash
    on public.password_reset_tokens (token_hash);
create index if not exists ix_password_reset_tokens_user_id
    on public.password_reset_tokens (user_id);

-- Profiles are owned by an account: the profile id is the account id.
alter table public.profiles drop constraint if exists profiles_id_fkey;
alter table public.profiles
    add constraint profiles_id_fkey
    foreign key (id) references public.users (id) on delete cascade;
