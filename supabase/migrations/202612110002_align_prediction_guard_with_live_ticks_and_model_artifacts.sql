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
