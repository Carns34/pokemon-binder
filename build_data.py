#!/usr/bin/env python3
"""Regenerate data.json for the virtual Pokémon binder from collection.csv + display_names.json.

Usage:  python3 build_data.py
Reads:  ../collection.csv (dex,name,status,source) and ../binder/display_names.json
Writes: data.json next to this script (only owned/missing status + display names; read-only site data).
"""
import csv, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "..", "collection.csv")
NAMES = os.path.join(HERE, "..", "binder", "display_names.json")
OUT = os.path.join(HERE, "data.json")
TOTAL = 1025
SPECIAL = {611: {"style": "halfway", "note": "Korean card — wants English copy"}}

def main():
    t0 = time.time()
    with open(CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with open(NAMES, encoding="utf-8") as f:
        names = {int(k): v for k, v in json.load(f).items()}
    by_dex = {}
    for r in rows:
        d = int(r["dex"])
        st = r["status"].strip().lower()
        if st not in ("owned", "missing"):
            sys.exit(f"#{d}: unexpected status {r['status']!r}")
        if d in by_dex:
            sys.exit(f"#{d}: duplicate row")
        by_dex[d] = st
    missing_dex = [d for d in range(1, TOTAL + 1) if d not in by_dex]
    if missing_dex or len(by_dex) != TOTAL:
        sys.exit(f"expected #{1}-#{TOTAL}; missing rows: {missing_dex}")
    entries = []
    for d in range(1, TOTAL + 1):
        e = {"n": d, "name": names.get(d) or f"#{d}", "owned": by_dex[d] == "owned"}
        if d in SPECIAL and e["owned"]:
            e.update(SPECIAL[d])
        entries.append(e)
    owned = sum(e["owned"] for e in entries)
    data = {"title": "Pokémon National Pokédex Binder", "total": TOTAL, "owned": owned,
            "missing": TOTAL - owned, "perPage": 16, "pokemon": entries}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)
    print(f"data.json: {TOTAL} entries, {owned} owned, {TOTAL - owned} missing ({time.time() - t0:.3f}s)")

if __name__ == "__main__":
    main()
