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
