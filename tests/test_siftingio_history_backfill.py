import pytest

from scripts.siftingio_history_backfill import backfill_recent_siftingio_history


@pytest.mark.asyncio
async def test_history_backfill_skips_cleanly_without_secrets(monkeypatch):
    monkeypatch.delenv("SIFTINGIO_API_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    result = await backfill_recent_siftingio_history()

    assert result == {"status": "SKIPPED", "reason": "missing_required_configuration"}
