# -*- coding: utf-8 -*-
"""Collect today's memory spot prices from the DRAMeXchange homepage -> data/memory/history.csv.
Run: python collect_memory.py   (once a day; rerunning the same day just refreshes the same rows)
Exit 1 when the page could not be read or no price row was found (the workflow keeps going;
check_health.py reports stale memory data).
"""
import sys, urllib.request
from memory_source import parse, merge_history, PAGE_URL, MEM_ITEMS

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}


def main():
    try:
        html = urllib.request.urlopen(urllib.request.Request(PAGE_URL, headers=UA), timeout=60).read().decode("utf-8", "replace")
    except Exception as e:
        print("ERROR fetch failed:", repr(e))
        return 1
    rows = parse(html, "live")
    if not rows:
        print("ERROR no price rows parsed - page layout may have changed")
        return 1
    added, total = merge_history(rows)
    keys = {r["key"]: r for r in rows}
    for it in MEM_ITEMS:
        r = keys.get(it["key"])
        print(("%-16s" % it["label"]), (r["date"] + " " + str(r["avg"])) if r else "MISSING")
    missing = [it["label"] for it in MEM_ITEMS if it["key"] not in keys]
    print(len(rows), "rows; added", added, "; history now", total)
    if missing:
        print("ERROR tracked items missing from page:", ", ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
