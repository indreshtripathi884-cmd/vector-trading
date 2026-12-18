#!/usr/bin/env python3
"""
YouTube Forex 100-Video Research Harvester
==========================================
Requirement: videos from 2025-01-01 to current month (Dec 2026) only.

For each video we capture, from the actual video page:
  - id, title, channel, upload date, duration, views
  - full description
  - full transcript (Whisper-derived captions shown on the page)

Output: /home/user/yt_forex/data/NN-<id>.json
"""
import json
import os
import re
import subprocess
import sys
import time

OUT = "/home/user/yt_forex/data"
os.makedirs(OUT, exist_ok=True)

# Searches designed to cover ALL forex strategy families, newest-first.
SEARCHES = [
    # core SMC / liquidity / ICT
    "forex trading strategy 2026 liquidity sweep",
    "smart money concepts forex full strategy 2026",
    "order block trading strategy forex 2026",
    "fair value gap fvg trading strategy forex 2026",
    "market structure shift choch bos forex strategy 2026",
    "ICT concepts 2026 forex trading model",
    "inducement liquidity trap forex 2026",
    "breaker block mitigation forex 2026",
    # classic price action
    "supply and demand trading strategy forex 2026",
    "support resistance trading strategy forex 2026",
    "trend line trading strategy forex 2026",
    "candlestick pattern strategy forex 2026",
    "price action trading course 2026 forex",
    "breakout retest strategy forex 2026",
    # session / time based
    "london session breakout strategy forex 2026",
    "new york session strategy forex 2026",
    "asian range strategy forex 2026",
    "killzone trading strategy forex 2026",
    "judas swing forex 2026",
    "candle range theory crt forex 2026",
    # gold / specific pairs
    "xauusd gold trading strategy 2026",
    "eurusd trading strategy 2026",
    "gbpusd trading strategy 2026",
    "usdjpy trading strategy 2026",
    # means / indicators
    "moving average strategy forex 2026",
    "rsi divergence strategy forex 2026",
    "macd strategy forex 2026",
    "bollinger band strategy forex 2026",
    "vwap trading strategy forex 2026",
    "fibonacci retracement strategy forex 2026",
    "elliott wave forex 2026",
    "ichimoku strategy forex 2026",
    # structure / models
    "top down analysis forex 2026",
    "multi timeframe analysis forex 2026",
    "scalping strategy forex 2026",
    "swing trading strategy forex 2026",
    "day trading strategy forex 2026 backtested",
    # risk / psych / systems
    "forex risk management position sizing 2026",
    "trading psychology forex 2026",
    "trading journal forex 2026",
    "prop firm challenge strategy forex 2026",
    "forex backtesting strategy 2026",
    "turtle soup strategy forex 2026",
    "mean reversion forex strategy 2026",
    "carry trade forex 2026",
    "news trading strategy forex 2026",
    "opening range breakout forex 2026",
    "session liquidity forex 2026 full course",
    "institutional order flow forex 2026",
    "gold scalping strategy 2026",
    "forex algo trading strategy 2026",
    "forex full course 2026 beginner to advanced",
]


def sh(cmd, timeout=120):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.stdout
    except Exception:
        return ""


def harvest():
    seen = {}
    if os.path.exists("/home/user/yt_forex/candidates.txt"):
        for line in open("/home/user/yt_forex/candidates.txt"):
            p = line.strip().split("|")
            if len(p) >= 2 and p[0]:
                seen[p[0]] = p

    for i, q in enumerate(SEARCHES):
        if i < int(os.environ.get("START_AT", "0")):
            continue
        print(f"[search {i+1}/{len(SEARCHES)}] {q}", flush=True)
        out = sh(
            'yt-dlp --flat-playlist --print "%(id)s|%(channel)s|%(title)s" '
            f'"ytsearch20:{q}"'
        )
        for line in out.splitlines():
            if line.count("|") >= 2 and not line.startswith("ERROR"):
                vid = line.split("|")[0]
                if vid and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) and vid not in seen:
                    seen[vid] = line.split("|")
        with open("/home/user/yt_forex/candidates.txt", "w") as f:
            for vid, parts in seen.items():
                f.write("|".join([vid] + parts[1:]) + "\n")
        print(f"   total candidates: {len(seen)}", flush=True)
        time.sleep(1)
    print("DONE candidates:", len(seen), flush=True)


if __name__ == "__main__":
    harvest()
