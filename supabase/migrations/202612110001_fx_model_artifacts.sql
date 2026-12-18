-- EUR/USD-only model artifact registry.
-- Artifacts are compact JSON parameters, never executable pickle/joblib payloads.
create table if not exists public.fx_model_artifacts (
  id uuid primary key default gen_random_uuid(),
  symbol text not null check (symbol = 'EUR/USD'),
  duration_minutes integer not null check (duration_minutes in (1,3,5,15,30)),
  version text not null,
  artifact jsonb not null,
  artifact_sha256 text not null,
  source text not null check (source = 'TwelveData'),
  training_rows integer not null check (training_rows > 0),
  test_samples integer not null check (test_samples >= 0),
  test_accuracy numeric,
  test_brier numeric,
  status text not null default 'CANDIDATE'
    check (status in ('CANDIDATE','ACTIVE','REJECTED','RETIRED')),
  created_at timestamptz not null default now(),
  unique (symbol, duration_minutes, version)
);
create index if not exists fx_model_artifacts_active_idx
  on public.fx_model_artifacts(symbol, duration_minutes, status, created_at desc);
alter table public.fx_model_artifacts enable row level security;
