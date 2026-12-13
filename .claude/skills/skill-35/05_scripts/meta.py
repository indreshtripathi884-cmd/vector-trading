#!/usr/bin/env python3
"""
Stage 1: harvest metadata (upload_date, duration, views) for candidates.
Stage 2: fetch full video page (description + Whisper transcript) via the
         Arena fetch_page tool, saved by the agent.
This script only does stage 1 and ranks candidates.
"""
import json
import os
import subprocess
import sys

CAND = "/home/user/yt_forex/candidates.txt"
META = "/home/user/yt_forex/meta.json"


def sh(cmd, timeout=600):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout, r.stderr


def load_json(path, default):
    if os.path.exists(path):
        try:
            return json.load(open(path))
        except Exception:
            return default
    return default


def main():
    lines = [l.strip() for l in open(CAND) if l.strip()]
    vids = [l.split("|")[0] for l in lines]
    titles = {l.split("|")[0]: "|".join(l.split("|")[1:]) for l in lines}
    meta = load_json(META, {})

    todo = [v for v in vids if v not in meta]
    # prioritise titles that literally say 2026/2025
    todo.sort(key=lambda v: 0 if ("2026" in titles[v] or "2025" in titles[v]) else 1)
    print("todo:", len(todo), flush=True)

    BATCH = 40
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        urls = " ".join(f'"https://www.youtube.com/watch?v={v}"' for v in batch)
        out, err = sh(
            'yt-dlp --skip-download --sleep-requests 0.4 '
            '--print "%(id)s\\t%(upload_date)s\\t%(duration)s\\t%(view_count)s\\t%(channel)s\\t%(title)s" '
            + urls
        )
        for line in out.splitlines():
            p = line.split("\t")
            if len(p) >= 6 and p[0]:
                meta[p[0]] = {
                    "id": p[0], "upload_date": p[1], "duration": int(p[2] or 0),
                    "views": int(p[3] or 0) if p[3].isdigit() else 0,
                    "channel": p[4], "title": p[5],
                }
        json.dump(meta, open(META, "w"), indent=1)
        print(f"  batch {i//BATCH+1}: meta now {len(meta)}", flush=True)

    # filter >= 2025-01-01
    good = {k: v for k, v in meta.items()
            if v["upload_date"] and v["upload_date"] >= "20250101"}
    print("TOTAL meta:", len(meta), " 2025+:", len(good), flush=True)
    json.dump(good, open("/home/user/yt_forex/meta_2025plus.json", "w"), indent=1)


if __name__ == "__main__":
    main()
