-- Restrict privileged Dukascopy RPCs to the ingestion service only.
-- These SECURITY DEFINER functions mutate backfill queue/cursor locks and must
-- not be callable by browser-facing anon/authenticated roles.
revoke all on function public.fx_dukascopy_record_failure(text, text, timestamptz, text, timestamptz, integer) from public, anon, authenticated;
revoke all on function public.fx_dukascopy_try_lock(text, text, text, integer) from public, anon, authenticated;
grant execute on function public.fx_dukascopy_record_failure(text, text, timestamptz, text, timestamptz, integer) to service_role;
grant execute on function public.fx_dukascopy_try_lock(text, text, text, integer) to service_role;
