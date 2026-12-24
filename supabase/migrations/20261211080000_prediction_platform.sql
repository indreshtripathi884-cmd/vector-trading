-- Additive production schema for Vektor's prediction service.
-- All writes are service-role only; no public client access to prediction internals.
create table if not exists public.fx_economic_events (
  id uuid primary key default gen_random_uuid(),
  provider text not null,
  event_key text not null unique,
  currency text not null,
  title text not null,
  impact text not null check (impact in ('LOW','MEDIUM','HIGH')),
  event_at timestamptz not null,
  actual text,
  forecast text,
  previous text,
  source_url text,
  ingested_at timestamptz not null default now()
);
create index if not exists fx_economic_events_event_at_idx on public.fx_economic_events(event_at);
alter table public.fx_economic_events enable row level security;
revoke all on public.fx_economic_events from anon, authenticated;
grant all on public.fx_economic_events to service_role;

create table if not exists public.fx_notification_outbox (
  id uuid primary key default gen_random_uuid(),
  kind text not null,
  payload jsonb not null,
  status text not null default 'PENDING' check (status in ('PENDING','SENT','FAILED')),
  attempts integer not null default 0,
  last_error text,
  created_at timestamptz not null default now(),
  sent_at timestamptz
);
create index if not exists fx_notification_outbox_pending_idx on public.fx_notification_outbox(status,created_at);
alter table public.fx_notification_outbox enable row level security;
revoke all on public.fx_notification_outbox from anon, authenticated;
grant all on public.fx_notification_outbox to service_role;

create table if not exists public.fx_model_monitoring (
  id bigint generated always as identity primary key,
  model_version text not null,
  symbol text not null,
  duration_minutes integer not null,
  sample_count integer not null default 0,
  correct_count integer not null default 0,
  brier_sum numeric not null default 0,
  last_evaluated_at timestamptz,
  drift_status text not null default 'INSUFFICIENT_DATA' check (drift_status in ('HEALTHY','WATCH','PAUSED','INSUFFICIENT_DATA')),
  detail text not null default '',
  updated_at timestamptz not null default now(),
  unique(model_version,symbol,duration_minutes)
);
alter table public.fx_model_monitoring enable row level security;
revoke all on public.fx_model_monitoring from anon, authenticated;
grant all on public.fx_model_monitoring to service_role;

create index if not exists fx_predictions_symbol_created_idx on public.fx_predictions(symbol,created_at desc);
create index if not exists fx_predictions_expiry_idx on public.fx_predictions(expires_at);
