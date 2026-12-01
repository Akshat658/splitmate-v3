-- Run once in Supabase SQL Editor. Only the backend database role accesses these tables.
create table if not exists public.splitmate_groups (
  id uuid primary key,
  owner_id uuid not null,
  document jsonb not null,
  revision bigint not null default 0,
  created_at timestamptz not null default now()
);
alter table public.splitmate_groups enable row level security;
revoke all on public.splitmate_groups from anon, authenticated;
-- Database credentials used by the server must have access to this table.
