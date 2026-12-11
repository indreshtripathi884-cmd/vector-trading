"""Ingest the USD/EUR macroeconomic calendar from Trading Economics.

Requires TRADING_ECONOMICS_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.
Only EUR/USD-relevant USD and EUR events are persisted. All provider values are
treated as untrusted data; no secrets are written to logs.
"""
from __future__ import annotations
import os
import logging
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
import httpx

log = logging.getLogger("vektor.economic_calendar")
BASE = "https://api.tradingeconomics.com"

COUNTRY_CURRENCY = {
    "united states": "USD",
    "euro area": "EUR",
    "germany": "EUR",
    "france": "EUR",
    "italy": "EUR",
    "spain": "EUR",
    "netherlands": "EUR",
    "belgium": "EUR",
    "austria": "EUR",
    "ireland": "EUR",
    "portugal": "EUR",
    "greece": "EUR",
    "finland": "EUR",
}

def utc_iso(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()

def main() -> int:
    api_key = os.getenv("TRADING_ECONOMICS_API_KEY", "").strip()
    sb_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not all((api_key, sb_url, sb_key)):
        raise SystemExit("TRADING_ECONOMICS_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")

    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=1)).date().isoformat()
    end = (now + timedelta(days=14)).date().isoformat()
    countries = quote("united states,euro area,germany,france,italy,spain,netherlands,belgium,austria,ireland,portugal,greece,finland", safe=",")
    url = f"{BASE}/calendar/country/{countries}/{start}/{end}"
    with httpx.Client(timeout=30.0) as client:
        response = client.get(url, params={"c": api_key, "f": "json"})
        response.raise_for_status()
        events = response.json()
        if not isinstance(events, list):
            raise RuntimeError("Trading Economics returned an unexpected calendar payload")

        rows = []
        for item in events:
            country = str(item.get("Country", "")).strip().lower()
            currency = COUNTRY_CURRENCY.get(country)
            if not currency or not item.get("CalendarId") or not item.get("Date") or not item.get("Event"):
                continue
            importance = int(item.get("Importance") or 1)
            rows.append({
                "provider": "TradingEconomics",
                "event_key": f"TE:{item['CalendarId']}",
                "currency": currency,
                "title": str(item["Event"])[:250],
                "impact": {1: "LOW", 2: "MEDIUM", 3: "HIGH"}.get(importance, "LOW"),
                "event_at": utc_iso(str(item["Date"])),
                "actual": item.get("Actual") or None,
                "forecast": item.get("Forecast") or item.get("TEForecast") or None,
                "previous": item.get("Previous") or None,
                "source_url": item.get("SourceURL") or (BASE + str(item.get("URL"))) if item.get("URL") else item.get("SourceURL"),
            })

        if rows:
            result = client.post(
                f"{sb_url}/rest/v1/fx_economic_events",
                params={"on_conflict": "event_key"},
                json=rows,
                headers={
                    "apikey": sb_key,
                    "Authorization": f"Bearer {sb_key}",
                    "Content-Type": "application/json",
                    "Prefer": "resolution=merge-duplicates,return=minimal",
                },
            )
            result.raise_for_status()
        log.info("economic_calendar_ingested events=%d window=%s..%s", len(rows), start, end)
        print({"status": "ok", "events_upserted": len(rows), "window_start": start, "window_end": end})
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
