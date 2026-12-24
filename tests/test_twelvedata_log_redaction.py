"""TwelveData worker must suppress httpx URL logging to protect API keys."""
import ast
from pathlib import Path


def test_twelvedata_worker_suppresses_httpx_url_logs():
    source = (Path(__file__).resolve().parents[1] / "scripts" / "twelvedata_backfill.py").read_text()
    tree = ast.parse(source)
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "setLevel"
    ]
    rendered = [ast.unparse(node) for node in calls]
    assert any("getLogger" in item and "httpx" in item and "setLevel(logging.WARNING)" in item for item in rendered)
    assert any("getLogger" in item and "httpcore" in item and "setLevel(logging.WARNING)" in item for item in rendered)


def test_shared_provider_module_suppresses_httpx_url_logs():
    source = (Path(__file__).resolve().parents[1] / "scripts" / "providers.py").read_text()
    tree = ast.parse(source)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Attribute) and node.func.attr == "setLevel"]
    rendered = [ast.unparse(node) for node in calls]
    assert any("getLogger" in item and "httpx" in item and "setLevel(logging.WARNING)" in item for item in rendered)
    assert any("getLogger" in item and "httpcore" in item and "setLevel(logging.WARNING)" in item for item in rendered)
