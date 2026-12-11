-- Make the public storage statistics view execute with the caller's
-- privileges and RLS policies rather than the view owner's privileges.
alter view public.v_dukascopy_storage_stats set (security_invoker = true);
