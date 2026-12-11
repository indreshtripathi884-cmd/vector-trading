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
