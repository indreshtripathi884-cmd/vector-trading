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
