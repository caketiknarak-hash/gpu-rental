# -*- coding: utf-8 -*-
"""One-off: rebuild memory price history from Wayback Machine snapshots of the DRAMeXchange homepage.
Run: python backfill_memory.py [--from 2024]
Raw pages are cached in data/cache/wayback/ (gitignored) so a rerun only fetches what is missing.
Rows go into data/memory/history.csv via memory_source.merge_history (live rows always win).
"""
import argparse, gzip, io, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from memory_source import parse, merge_history, HERE

CACHE = os.path.join(HERE, "data", "cache", "wayback")
UA = {"User-Agent": "gpu-rental-dashboard/1.0 (memory price backfill)"}
SLEEP = 1.0
WORKERS = 4  # a few parallel requests; each worker still waits SLEEP between its own requests


def get(url, timeout=90):
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="2024")
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    cdx = ("https://web.archive.org/cdx/search/cdx?url=dramexchange.com/&output=json&fl=timestamp"
           "&filter=statuscode:200&collapse=timestamp:8&from=" + a.start)
    stamps = [r[0] for r in json.loads(get(cdx))[1:]]
    print(len(stamps), "snapshots", stamps[0] if stamps else "", "->", stamps[-1] if stamps else "")
    rows, bad = [], []

    def fetch(ts):
        fp = os.path.join(CACHE, ts + ".html")
        if os.path.exists(fp):
            return None
        try:
            time.sleep(SLEEP)
            html = get("https://web.archive.org/web/%sid_/https://www.dramexchange.com/" % ts)
            with open(fp + ".part", "wb") as f:
                f.write(html)
            os.replace(fp + ".part", fp)
            return None
        except Exception as e:
            return (ts, repr(e))

    with ThreadPoolExecutor(WORKERS) as ex:
        for j, err in enumerate(ex.map(fetch, stamps)):
            if err:
                bad.append(err)
            if j % 25 == 0:
                print("fetched", j, "/", len(stamps), flush=True)
    for i, ts in enumerate(stamps):
        fp = os.path.join(CACHE, ts + ".html")
        if not os.path.exists(fp):
            continue
        with open(fp, "rb") as f:
            raw = f.read()
        if raw[:2] == bytes([0x1F, 0x8B]):  # some snapshots are served still gzip-compressed
            raw = gzip.decompress(raw)
        r = parse(raw.decode("utf-8", "replace"), "wayback:" + ts)
        if not r:
            bad.append((ts, "no rows parsed"))
        rows += r
        if i % 25 == 0:
            print(i, ts, len(r), "rows", flush=True)
    added, total = merge_history(rows)
    print("parsed", len(rows), "rows; added", added, "; history now", total)
    for b in bad:
        print("WARN", *b)


if __name__ == "__main__":
    sys.exit(main())
