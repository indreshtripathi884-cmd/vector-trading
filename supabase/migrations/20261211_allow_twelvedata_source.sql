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
