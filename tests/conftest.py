"""Ensure Dukascopy breaker/pacer isolation between tests."""
import pytest

@pytest.fixture(autouse=True)
def reset_dukascopy_runtime():
    # Import lazily so module is loaded
    try:
        from scripts import dukascopy_downloader as dd
        dd.reset_runtime_state()
    except Exception:
        pass
    yield
    try:
        from scripts import dukascopy_downloader as dd
        dd.reset_runtime_state()
    except Exception:
        pass
