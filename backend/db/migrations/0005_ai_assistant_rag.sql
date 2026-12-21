-- Week 4: AI Career Assistant conversations, messages, and RAG vector chunks for Neon PostgreSQL.

-- ---------------------------------------------------------------------------
-- Optional pgvector extension (enabled on Neon when permitted)
-- ---------------------------------------------------------------------------
do $$
begin
    create extension if not exists vector;
exception
    when others then
        null;
end $$;

-- ---------------------------------------------------------------------------
-- Conversations owned by an authenticated user
-- ---------------------------------------------------------------------------
create table if not exists public.chat_conversations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    title varchar(160) not null default 'New conversation',
    context_metadata jsonb not null default '{}'::jsonb,
    last_message_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists ix_chat_conversations_user_id
    on public.chat_conversations (user_id);
create index if not exists ix_chat_conversations_last_message_at
    on public.chat_conversations (last_message_at desc);
create index if not exists ix_chat_conversations_user_last_msg
    on public.chat_conversations (user_id, last_message_at desc);

drop trigger if exists chat_conversations_set_updated_at on public.chat_conversations;
create trigger chat_conversations_set_updated_at
    before update on public.chat_conversations
    for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Persisted messages within a conversation (with RAG sources & token usage)
-- ---------------------------------------------------------------------------
create table if not exists public.chat_messages (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null references public.chat_conversations (id) on delete cascade,
    user_id uuid not null references public.profiles (id) on delete cascade,
    role varchar(20) not null
        constraint chat_messages_role_check check (role in ('user', 'assistant')),
    content text not null,
    mode varchar(24),
    model varchar(120),
    sources jsonb not null default '[]'::jsonb,
    prompt_tokens integer,
    completion_tokens integer,
    total_tokens integer,
    created_at timestamptz not null default now()
);

create index if not exists ix_chat_messages_conversation_id
    on public.chat_messages (conversation_id);
create index if not exists ix_chat_messages_user_id
    on public.chat_messages (user_id);
create index if not exists ix_chat_messages_conversation_created
    on public.chat_messages (conversation_id, created_at asc);

-- ---------------------------------------------------------------------------
-- RAG document chunks (supports both pgvector and JSONB embedding fallback)
-- ---------------------------------------------------------------------------
create table if not exists public.rag_document_chunks (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles (id) on delete cascade,
    source_type varchar(40) not null,
    source_id varchar(120) not null,
    source_label varchar(200) not null default '',
    chunk_index integer not null default 0,
    content text not null,
    content_hash varchar(64) not null,
    metadata_json jsonb not null default '{}'::jsonb,
    embedding_provider varchar(60) not null default 'local',
    embedding_model varchar(120) not null default '',
    embedding_dim integer not null default 256,
    embedding_json jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_rag_chunks_user_source_idx unique (user_id, source_type, source_id, chunk_index)
);

create index if not exists ix_rag_chunks_user_id
    on public.rag_document_chunks (user_id);
create index if not exists ix_rag_chunks_source_type
    on public.rag_document_chunks (source_type);
create index if not exists ix_rag_chunks_content_hash
    on public.rag_document_chunks (content_hash);
create index if not exists ix_rag_chunks_user_source
    on public.rag_document_chunks (user_id, source_type, source_id);

drop trigger if exists rag_document_chunks_set_updated_at on public.rag_document_chunks;
create trigger rag_document_chunks_set_updated_at
    before update on public.rag_document_chunks
    for each row execute function public.set_updated_at();

-- Add native pgvector column and cosine HNSW index only when pgvector is enabled.
do $$
begin
    if exists (select 1 from pg_extension where extname = 'vector') then
        if not exists (
            select 1
            from information_schema.columns
            where table_schema = 'public'
              and table_name = 'rag_document_chunks'
              and column_name = 'embedding'
        ) then
            alter table public.rag_document_chunks add column embedding vector(256);
        end if;
        execute 'create index if not exists ix_rag_chunks_embedding_cosine on public.rag_document_chunks using hnsw (embedding vector_cosine_ops)';
    end if;
exception
    when others then
        null;
end $$;
