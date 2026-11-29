# -*- coding: utf-8 -*-
"""Memory (DRAM / NAND) spot prices from the public DRAMeXchange homepage (TrendForce).

Shared by collect_memory.py (today's page, once a day) and backfill_memory.py (Wayback Machine
snapshots of the same page since 2024). Both write rows into data/memory/history.csv:
  date        price date = the table's own "Last Update" date (not the day we fetched it)
  table       DRAM Spot Price / Module Spot Price / Wafer Spot Price / GDDR Spot Price / Flash Spot Price ...
  key         normalised item name (lower case, no spaces) - spacing changed over the years
  item        item name as printed
  avg, high, low   Session Average, Session High, Session Low (USD)
  source      "live" or the Wayback timestamp
"""
import csv, io, os, re
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, "data", "memory", "history.csv")
PAGE_URL = "https://www.dramexchange.com/"
FIELDS = ["date", "table", "key", "item", "avg", "high", "low", "source"]
ATTRIBUTION = "DRAMeXchange (TrendForce) public spot price tables, https://www.dramexchange.com/ ; history from Wayback Machine snapshots"

# Items shown on the page. key = normalised name (see norm()). cadence: daily table or weekly table.
MEM_ITEMS = [
    {"key": "ddr516gb(2gx8)4800/5600", "label": "DDR5 16Gb", "group": "dram", "cadence": "daily",
     "note": "ชิป DDR5 16Gb ตลาด spot (ราคาต่อชิป)"},
    {"key": "ddr416gb(2gx8)3200", "label": "DDR4 16Gb", "group": "dram", "cadence": "daily",
     "note": "ชิป DDR4 16Gb ตลาด spot (ราคาต่อชิป) ข้อมูลยาวสุด"},
    {"key": "ddr5rdimm32gb4800/5600", "label": "DDR5 RDIMM 32GB", "group": "module", "cadence": "weekly",
     "note": "แรมเซิร์ฟเวอร์ 32GB (ราคาต่อแผง) ใกล้งานดาต้าเซ็นเตอร์ที่สุด"},
    {"key": "gddr68gb", "label": "GDDR6 8Gb", "group": "gddr", "cadence": "weekly",
     "note": "แรมการ์ดจอ GDDR6 (ราคาต่อชิป)"},
    {"key": "512gbtlc", "label": "NAND 512Gb TLC", "group": "nand", "cadence": "weekly",
     "note": "แผ่นเวเฟอร์ NAND 512Gb TLC (ราคาต่อหน่วย) ตัวแทนราคา SSD"},
]

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
NUM = re.compile(r"^-?[\d,]+(\.\d+)?$")


def norm(name):
    return re.sub(r"\s+", "", name).lower()


def _tokens(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", html, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&")
    return [x.strip() for x in t.split("|") if x.strip()]


def _date(tok):
    """'Last Update: Nov.27 2026    18:10 (GMT+8)' -> '2026-11-27'"""
    m = re.search(r"Last Update\s*:?\s*([A-Za-z]{3})[a-z]*\.?\s*(\d{1,2}),?\s*(\d{4})", tok)
    if not m or m.group(1).lower() not in MONTHS:
        return None
    return datetime(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2))).strftime("%Y-%m-%d")


def parse(html, source):
    """All price rows of every table on the page that has a 'Last Update' header."""
    tok = _tokens(html)
    rows, table, date = [], None, None
    for i, x in enumerate(tok):
        if x.startswith("Last Update"):
            d = _date(x)
            if d:
                date = d
                table = tok[i - 1] if i and not tok[i - 1].startswith("Last Update") else table
            continue
        if date is None or NUM.match(x) or x in ("Item", "History"):
            continue
        nxt = tok[i + 1:i + 6]
        if len(nxt) == 5 and all(NUM.match(v) for v in nxt):
            hi1, lo1, sh, sl, avg = (float(v.replace(",", "")) for v in nxt)
            if avg <= 0:
                continue
            rows.append({"date": date, "table": table or "", "key": norm(x), "item": x,
                         "avg": avg, "high": sh, "low": sl, "source": source})
    return rows


def load_history():
    if not os.path.exists(HIST):
        return []
    with io.open(HIST, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def merge_history(new_rows):
    """Add rows; one row per (table, key, date). A live row replaces an archived one for the same date."""
    cur = {(r["table"], r["key"], r["date"]): r for r in load_history()}
    added = 0
    for r in new_rows:
        k = (r["table"], r["key"], r["date"])
        if k not in cur:
            added += 1
            cur[k] = r
        elif r["source"] == "live":
            cur[k] = r
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    out = sorted(cur.values(), key=lambda r: (r["table"], r["key"], r["date"]))
    with io.open(HIST, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in out:
            w.writerow({k: r[k] for k in FIELDS})
    return added, len(out)
