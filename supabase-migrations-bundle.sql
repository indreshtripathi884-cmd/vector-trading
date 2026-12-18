-- Supabase Migrations Bundle — Q BOT A-Z
-- Generated: 2026-12-18, Project: atnkvecpnljolefuvfsw
-- Run this entire file in Supabase SQL Editor if creating new project


-- ========================================
-- Migration: 202612110001_fx_model_artifacts.sql
-- ========================================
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


-- ========================================
-- Migration: 202612110002_align_prediction_guard_with_live_ticks_and_model_artifacts.sql
-- ========================================
-- Align the immutable prediction insert guard with the live inference data path.
-- The inference API uses SiftingIO minute bars and fx_model_artifacts, not the
-- legacy fx_candles/fx_model_versions tables.

CREATE OR REPLACE FUNCTION public.fx_reject_unready_prediction()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'public'
AS $function$
DECLARE
    n bigint := 0;
    oldest timestamptz;
    latest timestamptz;
    model_ok boolean := false;
    compact_symbol text;
BEGIN
    compact_symbol := replace(NEW.symbol, '/', '');

    IF NEW.source = 'SiftingIO tick mid' THEN
        SELECT count(*),
               min(to_timestamp(minute_ms / 1000.0)),
               max(to_timestamp(minute_ms / 1000.0))
          INTO n, oldest, latest
          FROM public.vektor_private_tick_bars
         WHERE symbol = compact_symbol
           AND minute_ms >= (extract(epoch FROM (now() - interval '40 minutes')) * 1000)::bigint;
    ELSE
        SELECT count(*), min(candle_time), max(candle_time)
          INTO n, oldest, latest
          FROM public.fx_candles
         WHERE symbol = NEW.symbol
           AND source = NEW.source
           AND candle_time >= now() - interval '40 minutes';

        IF n < 20 THEN
            SELECT count(*), min(candle_time), max(candle_time)
              INTO n, oldest, latest
              FROM public.fx_dukascopy_candles
             WHERE symbol = compact_symbol
               AND timeframe = 'M1'
               AND source = NEW.source
               AND candle_time >= now() - interval '40 minutes';
        END IF;
    END IF;

    IF n < 20 OR latest IS NULL
       OR latest < now() - interval '120 seconds'
       OR latest > now() + interval '5 seconds' THEN
        RAISE EXCEPTION 'Fresh source-matched market data required for prediction';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM public.fx_model_artifacts
         WHERE symbol = NEW.symbol
           AND duration_minutes = NEW.duration_minutes
           AND version = NEW.model_version
           AND status = 'ACTIVE'
           AND test_samples >= 500
    ) INTO model_ok;

    IF NOT model_ok THEN
        RAISE EXCEPTION 'Validated active production model artifact required';
    END IF;

    IF NEW.created_at > now() + interval '5 seconds'
       OR NEW.expires_at <= NEW.created_at
       OR NEW.expires_at > NEW.created_at + make_interval(mins => NEW.duration_minutes) + interval '10 seconds' THEN
        RAISE EXCEPTION 'Invalid prediction timestamps';
    END IF;

    RETURN NEW;
END;
$function$;


-- ========================================
-- Migration: 20261211065006_restrict_dukascopy_rpc_to_service_role.sql
-- ========================================
-- Restrict privileged Dukascopy RPCs to the ingestion service only.
-- These SECURITY DEFINER functions mutate backfill queue/cursor locks and must
-- not be callable by browser-facing anon/authenticated roles.
revoke all on function public.fx_dukascopy_record_failure(text, text, timestamptz, text, timestamptz, integer) from public, anon, authenticated;
revoke all on function public.fx_dukascopy_try_lock(text, text, text, integer) from public, anon, authenticated;
grant execute on function public.fx_dukascopy_record_failure(text, text, timestamptz, text, timestamptz, integer) to service_role;
grant execute on function public.fx_dukascopy_try_lock(text, text, text, integer) to service_role;


-- ========================================
-- Migration: 20261211065248_secure_dukascopy_storage_stats_view.sql
-- ========================================
-- Make the public storage statistics view execute with the caller's
-- privileges and RLS policies rather than the view owner's privileges.
alter view public.v_dukascopy_storage_stats set (security_invoker = true);


-- ========================================
-- Migration: 20261211080000_prediction_platform.sql
-- ========================================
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


-- ========================================
-- Migration: 20261211120000_source_aware_siftingio_training.sql
-- ========================================
-- Support source-matched SiftingIO model artifacts and permit safe abstention rows.
-- Directional predictions still require an ACTIVE model for the exact source,
-- symbol, horizon and version. NO SIGNAL with abstain-v1 requires fresh market
-- data but does not pretend that a trained model exists.

ALTER TABLE public.fx_model_artifacts
  DROP CONSTRAINT IF EXISTS fx_model_artifacts_source_check;

ALTER TABLE public.fx_model_artifacts
  ADD CONSTRAINT fx_model_artifacts_source_check
  CHECK (source IN ('TwelveData', 'SiftingIO tick mid'));

CREATE OR REPLACE FUNCTION public.fx_reject_unready_prediction()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'public', 'pg_catalog'
AS $function$
DECLARE
    n bigint := 0;
    latest timestamptz;
    model_ok boolean := false;
    compact_symbol text;
BEGIN
    compact_symbol := replace(NEW.symbol, '/', '');

    IF NEW.source = 'SiftingIO tick mid' THEN
        SELECT count(*),
               max(to_timestamp(minute_ms / 1000.0))
          INTO n, latest
          FROM public.vektor_private_tick_bars
         WHERE symbol = compact_symbol
           AND source = NEW.source
           AND minute_ms >= (extract(epoch FROM (now() - interval '40 minutes')) * 1000)::bigint;
    ELSE
        SELECT count(*), max(candle_time)
          INTO n, latest
          FROM public.fx_candles
         WHERE symbol = NEW.symbol
           AND source = NEW.source
           AND candle_time >= now() - interval '40 minutes';

        IF n < 20 THEN
            SELECT count(*), max(candle_time)
              INTO n, latest
              FROM public.fx_dukascopy_candles
             WHERE symbol = compact_symbol
               AND timeframe = 'M1'
               AND source = NEW.source
               AND candle_time >= now() - interval '40 minutes';
        END IF;
    END IF;

    IF n < 20 OR latest IS NULL
       OR latest < now() - interval '120 seconds'
       OR latest > now() + interval '5 seconds' THEN
        RAISE EXCEPTION 'Fresh source-matched market data required for prediction';
    END IF;

    -- Directional signals and model-backed abstentions require the exact
    -- ACTIVE artifact. The explicit abstain-v1 sentinel is allowed only for
    -- NO SIGNAL, so missing compatible models cannot cause write failures.
    IF NEW.direction IN ('UP', 'DOWN')
       OR (NEW.direction = 'NO SIGNAL' AND NEW.model_version <> 'abstain-v1') THEN
        SELECT EXISTS (
            SELECT 1
              FROM public.fx_model_artifacts
             WHERE symbol = NEW.symbol
               AND duration_minutes = NEW.duration_minutes
               AND version = NEW.model_version
               AND source = NEW.source
               AND status = 'ACTIVE'
               AND test_samples >= 500
        ) INTO model_ok;

        IF NOT model_ok THEN
            RAISE EXCEPTION 'Validated active source-matched production model artifact required';
        END IF;
    ELSIF NEW.direction <> 'NO SIGNAL' THEN
        RAISE EXCEPTION 'Unsupported prediction direction';
    END IF;

    IF NEW.created_at > now() + interval '5 seconds'
       OR NEW.expires_at <= NEW.created_at
       OR NEW.expires_at > NEW.created_at + make_interval(mins => NEW.duration_minutes) + interval '10 seconds' THEN
        RAISE EXCEPTION 'Invalid prediction timestamps';
    END IF;

    RETURN NEW;
END;
$function$;


-- ========================================
-- Migration: 20261211_allow_twelvedata_source.sql
-- ========================================
-- Allow TwelveData source in fx_dukascopy_candles (2023-01-01+ backfill).
-- Previously constrained to Dukascopy only, which blocked TwelveData fallback persistence.
-- This is additive and does not delete data.

begin;

alter table public.fx_dukascopy_candles
  drop constraint if exists fx_dukascopy_candles_source_check;

alter table public.fx_dukascopy_candles
  add constraint fx_dukascopy_candles_source_check
  check (source in ('Dukascopy', 'TwelveData'));

-- Also ensure fx_candles allows same (it already allows Twelve Data with space, but we normalize to TwelveData)
-- No change needed for fx_candles.

commit;


-- ========================================
-- Migration: 20261211_dukascopy_backfill_recovery.sql
-- ========================================
-- Dukascopy backfill recovery: durable failed-hour queue, gap tracking,
-- cursor locking and monitoring counters.
--
-- Additive and idempotent. It never deletes candles and never resets a
-- cursor to an earlier or later date: the only cursor change here aligns an
-- existing non-hour-aligned value back to its own hour, which removes the
-- 17-minute drift created by the old worker.

begin;

create table if not exists public.fx_dukascopy_failed_hours (
    symbol           text        not null,
    timeframe        text        not null,
    hour_start       timestamptz not null,
    status           text        not null default 'PENDING', -- PENDING|RETRY|DEAD|RESOLVED
    attempts         integer     not null default 0,
    last_error       text,
    first_seen_at    timestamptz not null default now(),
    last_attempt_at  timestamptz,
    next_retry_at    timestamptz not null default now(),
    resolved_at      timestamptz,
    constraint fx_dukascopy_failed_hours_pkey primary key (symbol, timeframe, hour_start)
);

create index if not exists idx_dukascopy_failed_due
    on public.fx_dukascopy_failed_hours (symbol, timeframe, status, next_retry_at);

alter table public.fx_dukascopy_failed_hours enable row level security;

create table if not exists public.fx_dukascopy_gaps (
    symbol        text        not null,
    timeframe     text        not null,
    gap_start     timestamptz not null,
    gap_end       timestamptz not null,
    hours         integer     not null default 1,
    kind          text        not null default 'MISSING', -- MISSING|EMPTY|UNVERIFIED
    status        text        not null default 'OPEN',    -- OPEN|RESOLVED|PERMANENT
    attempts      integer     not null default 0,
    detail        text,
    detected_at   timestamptz not null default now(),
    resolved_at   timestamptz,
    constraint fx_dukascopy_gaps_pkey primary key (symbol, timeframe, gap_start)
);

create index if not exists idx_dukascopy_gaps_open
    on public.fx_dukascopy_gaps (status, symbol, timeframe, gap_start);

alter table public.fx_dukascopy_gaps enable row level security;

alter table public.fx_dukascopy_backfill_state
    add column if not exists last_attempt_at    timestamptz,
    add column if not exists last_success_at    timestamptz,
    add column if not exists failed_hours       integer not null default 0,
    add column if not exists missing_hours      integer not null default 0,
    add column if not exists stored_candles     bigint  not null default 0,
    add column if not exists max_candle_time    timestamptz,
    add column if not exists rows_beyond_cursor bigint  not null default 0,
    add column if not exists retry_queue_size   integer not null default 0,
    add column if not exists lock_owner         text,
    add column if not exists lock_expires_at    timestamptz;

alter table public.fx_dukascopy_import_log
    add column if not exists failed_hours integer not null default 0,
    add column if not exists empty_hours  integer not null default 0;

-- Align drifting cursors to their own hour. This is not a reset: the date and
-- hour are preserved. It removes the 20:17:17.99027 style boundaries that the
-- old worker wrote and that always produced a partial first/last hour.
update public.fx_dukascopy_backfill_state
   set next_start = date_trunc('hour', next_start)
 where next_start <> date_trunc('hour', next_start);

-- Atomic failed-hour record. Increments attempts and moves the hour to DEAD
-- after p_max_attempts, so a broken hour cannot block the cursor forever.
create or replace function public.fx_dukascopy_record_failure(
    p_symbol        text,
    p_timeframe     text,
    p_hour          timestamptz,
    p_error         text,
    p_next_retry_at timestamptz,
    p_max_attempts  integer default 8
) returns text
language plpgsql
security definer
set search_path = public
as $$
declare
    v_status text;
begin
    insert into public.fx_dukascopy_failed_hours
        (symbol, timeframe, hour_start, status, attempts, last_error, last_attempt_at, next_retry_at)
    values
        (p_symbol, p_timeframe, p_hour, 'PENDING', 1, left(coalesce(p_error, ''), 1000), now(), p_next_retry_at)
    on conflict (symbol, timeframe, hour_start) do update
        set attempts        = public.fx_dukascopy_failed_hours.attempts + 1,
            status          = case
                                when public.fx_dukascopy_failed_hours.status = 'DEAD' then 'DEAD'
                                when public.fx_dukascopy_failed_hours.attempts + 1 >= p_max_attempts then 'DEAD'
                                else 'RETRY'
                              end,
            last_error      = left(coalesce(p_error, ''), 1000),
            last_attempt_at = now(),
            next_retry_at   = p_next_retry_at,
            resolved_at     = null;

    select status into v_status
      from public.fx_dukascopy_failed_hours
     where symbol = p_symbol and timeframe = p_timeframe and hour_start = p_hour;
    return v_status;
end;
$$;

-- Optimistic per-cursor lock so two workers cannot process the same
-- symbol/timeframe. Expires automatically, so a crash cannot deadlock it.
create or replace function public.fx_dukascopy_try_lock(
    p_symbol      text,
    p_timeframe   text,
    p_owner       text,
    p_ttl_seconds integer default 3600
) returns boolean
language plpgsql
security definer
set search_path = public
as $$
begin
    update public.fx_dukascopy_backfill_state
       set lock_owner      = p_owner,
           lock_expires_at = now() + make_interval(secs => greatest(60, p_ttl_seconds))
     where symbol = p_symbol
       and timeframe = p_timeframe
       and (lock_expires_at is null
            or lock_expires_at < now()
            or lock_owner = p_owner);
    return found;
end;
$$;

grant execute on function public.fx_dukascopy_record_failure(text, text, timestamptz, text, timestamptz, integer) to service_role;
grant execute on function public.fx_dukascopy_try_lock(text, text, text, integer) to service_role;

commit;


-- ========================================
-- Migration: 20261211_dukascopy_skip_not_attempt.sql
-- ========================================
-- A circuit-open skip is not a provider attempt.
--
-- fetch_range marks the hours it never sent (because the breaker was open)
-- with error 'circuit_open: skipped'. Those hours were counted as failed
-- attempts, so a provider outage could dead-letter hours that were never
-- tried. This replaces fx_dukascopy_record_failure with an early return for
-- those rows. Idempotent.

create or replace function public.fx_dukascopy_record_failure(
  p_symbol text,
  p_timeframe text,
  p_hour timestamptz,
  p_error text,
  p_next_retry_at timestamptz,
  p_max_attempts integer default 8
)
returns text
language plpgsql
security definer
set search_path to 'public'
as $function$
declare v_status text;
begin
    -- An hour skipped because the circuit breaker was open was never sent to
    -- the provider, so it must not consume a retry attempt.
    if coalesce(p_error,'') like 'circuit_open%' then
        select status into v_status from public.fx_dukascopy_failed_hours
         where symbol = p_symbol and timeframe = p_timeframe and hour_start = p_hour;
        return coalesce(v_status, 'SKIPPED');
    end if;

    insert into public.fx_dukascopy_failed_hours
        (symbol, timeframe, hour_start, status, attempts, last_error, last_attempt_at, next_retry_at)
    values (p_symbol, p_timeframe, p_hour, 'PENDING', 1, left(coalesce(p_error,''),1000), now(), p_next_retry_at)
    on conflict (symbol, timeframe, hour_start) do update
        set attempts = public.fx_dukascopy_failed_hours.attempts + 1,
            status = case when public.fx_dukascopy_failed_hours.status = 'DEAD' then 'DEAD'
                          when public.fx_dukascopy_failed_hours.attempts + 1 >= p_max_attempts then 'DEAD'
                          else 'RETRY' end,
            last_error = left(coalesce(p_error,''),1000),
            last_attempt_at = now(), next_retry_at = p_next_retry_at, resolved_at = null;
    select status into v_status from public.fx_dukascopy_failed_hours
     where symbol = p_symbol and timeframe = p_timeframe and hour_start = p_hour;
    return v_status;
end; $function$;

