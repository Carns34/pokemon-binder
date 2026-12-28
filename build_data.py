#!/usr/bin/env python3
"""Regenerate data.json for the virtual Pokémon binder from collection.csv + display_names.json.

Usage:  python3 build_data.py
Reads:  ../collection.csv (dex,name,status,source), ../binder/display_names.json,
        ../cards.json + ../cards/<dex>.webp (exact TCG card scans, optional),
        ../pack_analysis.json (best packs to buy, optional),
        ../prices.json (TCGplayer market prices from ../update_prices.py, optional)
Writes: data.json next to this script (only owned/missing status + display names; read-only site data).
"""
import csv, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "..", "collection.csv")
NAMES = os.path.join(HERE, "..", "binder", "display_names.json")
OUT = os.path.join(HERE, "data.json")
TOTAL = 1025
CARDS_JSON = os.path.join(HERE, "..", "cards.json")
CARDS_DIR = os.path.join(HERE, "..", "cards")
SITE_CARDS = os.path.join(HERE, "cards")
PACKS_JSON = os.path.join(HERE, "..", "pack_analysis.json")
SPECIAL = {611: {"style": "halfway", "note": "Korean card — wants English copy"}, 760: {"style": "halfway", "note": "Korean card — wants English copy"}, 359: {"replace": True, "note": "McDonald's promo — to be replaced"}, 448: {"replace": True, "note": "McDonald's promo — to be replaced"}, 571: {"replace": True, "note": "McDonald's promo — to be replaced"}, 1005: {"replace": True, "note": "McDonald's promo — to be replaced"}}
# personal notes shown in the card viewer / stats drawer
PERSONAL_NOTES = {25: "Found by Bella", 611: "Korean card — looking for English copy", 760: "Korean card — looking for English copy", 359: "McDonald's promo — to be replaced", 448: "McDonald's promo — to be replaced", 571: "McDonald's promo — to be replaced", 1005: "McDonald's promo — to be replaced"}
REGIONS = [("Kanto", 1, 151), ("Johto", 152, 251), ("Hoenn", 252, 386), ("Sinnoh", 387, 493),
           ("Unova", 494, 649), ("Kalos", 650, 721), ("Alola", 722, 809), ("Galar", 810, 905),
           ("Paldea", 906, 1025)]
TOP_PACKS = 8
PRICES_JSON = os.path.join(HERE, "..", "prices.json")
TOP_VALUE = 10

BOOSTER_DB = os.path.join(HERE, "..", "pack_data", "cards_db.json")
BOOSTER_META = os.path.join(HERE, "..", "pack_analysis.json")
PACK_ART_DIR = os.path.join(HERE, "packs")
NON_BOOSTER_SETS = {"mep", "svp", "m26", "2024sv"}
BOOSTER_SUBSETS = {
    "swsh9": [("swsh9tg", "")],
    "swsh10": [("swsh10tg", "")],
    "swsh11": [("swsh11tg", "")],
    "swsh12": [("swsh12tg", "")],
    "swsh4.5": [("swsh4.5sv", "")],
    "swsh12.5": [("swsh12.5gg", "")],
    "30th": [("30th-c", "CC")],
    "cel25": [("cel25cc", "")],
}
# Released English booster sets from Sword & Shield, Scarlet & Violet, and Mega Evolution.
MODERN_BOOSTER_SETS = [
    "swsh1", "swsh2", "swsh3", "swsh3.5", "swsh4", "swsh4.5", "swsh5", "swsh6", "swsh7", "swsh8",
    "swsh9", "swsh10", "swsh10.5", "swsh11", "swsh12", "swsh12.5", "cel25",
    "sv01", "sv02", "sv03", "sv03.5", "sv04", "sv04.5", "sv05", "sv06", "sv06.5", "sv07", "sv08",
    "sv08.5", "sv09", "sv10", "sv10.5b", "sv10.5w",
    "me01", "me02", "me02.5", "me03", "me04", "me05", "me06", "30th",
]
MODERN_SET_NAMES = {
    "swsh1": "Sword & Shield",
    "swsh2": "Rebel Clash",
    "swsh3": "Darkness Ablaze",
    "swsh3.5": "Champion's Path",
    "swsh4": "Vivid Voltage",
    "swsh6": "Chilling Reign",
    "swsh7": "Evolving Skies",
    "swsh8": "Fusion Strike",
    "swsh10.5": "Pokémon GO",
    "swsh11": "Lost Origin",
    "swsh12": "Silver Tempest",
    "cel25": "Celebrations",
}

# Sets whose cover shows one TCGplayer product photo that already pictures every pack art.
PACK_COMPILATION = {"sv06", "sv03", "sv02", "swsh9", "swsh5", "swsh4.5", "swsh10", "swsh1", "swsh2", "swsh3", "swsh3.5", "swsh4", "swsh6", "swsh7", "swsh8", "swsh11", "swsh12"}

def _num_key(local_id):
    s = str(local_id)
    digits = "".join(ch for ch in s if ch.isdigit())
    prefix = "".join(ch for ch in s if not ch.isdigit())
    if digits:
        return (0 if not prefix else 1, prefix, int(digits), s)
    return (2, s, 0, s)

def _norm_code(code):
    left = str(code or "").split("/")[0].strip().upper()
    if left.isdigit():
        return str(int(left))
    return left

BOOSTER_IMG_MAP = os.path.join(HERE, "booster_card_images.json")
_BOOSTER_IMGS = None

def _booster_img(sid, key):
    global _BOOSTER_IMGS
    if _BOOSTER_IMGS is None:
        if os.path.exists(BOOSTER_IMG_MAP):
            with open(BOOSTER_IMG_MAP, encoding="utf-8") as f:
                _BOOSTER_IMGS = json.load(f)
        else:
            _BOOSTER_IMGS = {}
    return (_BOOSTER_IMGS.get(sid) or {}).get(key)

def booster_pack_price(sid):
    path = os.path.join(HERE, "..", "booster_pack_prices.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return (json.load(f).get("sets") or {}).get(sid)
    except Exception:
        return None

BOOSTER_RELEASE_DATES = {
    "swsh1": "2020-02-07",
    "swsh2": "2020-05-01",
    "swsh3": "2020-08-14",
    "swsh3.5": "2020-09-25",
    "swsh4": "2020-11-13",
    "swsh4.5": "2021-02-19",
    "swsh5": "2021-03-19",
    "swsh6": "2021-06-18",
    "swsh7": "2021-08-27",
    "cel25": "2021-10-08",
    "swsh8": "2021-11-12",
    "swsh9": "2022-02-25",
    "swsh10": "2022-05-27",
    "swsh10.5": "2022-07-01",
    "swsh11": "2022-09-09",
    "swsh12": "2022-11-11",
    "swsh12.5": "2023-01-20",
    "sv01": "2023-03-31",
    "sv02": "2023-06-09",
    "sv03": "2023-08-11",
    "sv03.5": "2023-09-22",
    "sv04": "2023-11-03",
    "sv04.5": "2024-01-26",
    "sv05": "2024-03-22",
    "sv06": "2024-05-24",
    "sv06.5": "2024-08-02",
    "sv07": "2024-09-13",
    "sv08": "2024-11-08",
    "sv08.5": "2025-01-17",
    "sv09": "2025-03-28",
    "sv10": "2025-05-30",
    "sv10.5b": "2025-07-18",
    "sv10.5w": "2025-07-18",
    "me01": "2025-09-26",
    "me02": "2025-11-14",
    "me02.5": "2026-01-30",
    "me03": "2026-03-27",
    "me04": "2026-05-22",
    "me05": "2026-07-17",
    "30th": "2026-09-16",
    "me06": "2026-11-06",
    "sm4": "2017-11-03",
    "sm8": "2018-11-02",
    "sm10": "2019-05-03",
    "sm11": "2019-08-02"
}

BOOSTER_CARD_PRICES = os.path.join(HERE, "..", "booster_card_prices.json")
_BOOSTER_CARD_PRICES = None

def booster_card_price(sid, key):
    global _BOOSTER_CARD_PRICES
    if _BOOSTER_CARD_PRICES is None:
        if os.path.exists(BOOSTER_CARD_PRICES):
            try:
                with open(BOOSTER_CARD_PRICES, encoding="utf-8") as f:
                    _BOOSTER_CARD_PRICES = json.load(f).get("sets") or {}
            except Exception:
                _BOOSTER_CARD_PRICES = {}
        else:
            _BOOSTER_CARD_PRICES = {}
    val = (_BOOSTER_CARD_PRICES.get(sid) or {}).get(key)
    return val if isinstance(val, (int, float)) else None

def build_booster_binders(entries, cards):
    if not os.path.exists(BOOSTER_DB):
        return []
    with open(BOOSTER_DB, encoding="utf-8") as f:
        db = json.load(f)
    meta = {}
    if os.path.exists(BOOSTER_META):
        with open(BOOSTER_META, encoding="utf-8") as f:
            meta = json.load(f).get("sets", {})
    names = {e["n"]: e["name"] for e in entries}
    owned_by_set = {}
    for d, c in cards.items():
        sid = c.get("set_id")
        if not sid or sid in NON_BOOSTER_SETS or sid not in db:
            continue
        if not entries[d - 1].get("owned"):
            continue
        owned_by_set.setdefault(sid, []).append(d)
    out = []
    set_ids = list(owned_by_set)
    for sid in MODERN_BOOSTER_SETS:
        if sid in db and sid not in owned_by_set:
            set_ids.append(sid)
            owned_by_set[sid] = []
    for sid in set_ids:
        owned_dex = owned_by_set[sid]
        info = meta.get(sid, {})
        cache_name = ""
        cache_date = ""
        cache_series = ""
        cache_path = os.path.join(HERE, "..", "set_cache", f"{sid}.json")
        if os.path.exists(cache_path):
            try:
                with open(cache_path, encoding="utf-8") as f:
                    cached = json.load(f)
                cache_name = cached.get("name") or ""
                cache_date = cached.get("releaseDate") or ""
                serie = cached.get("serie") or {}
                cache_series = serie.get("name") if isinstance(serie, dict) else ""
            except Exception:
                pass
        set_name = info.get("set_name") or MODERN_SET_NAMES.get(sid) or cache_name or next((cards[d].get("set_name") for d in owned_dex), sid)
        if not info.get("series") and cache_series:
            info = dict(info)
            info["series"] = cache_series
        if not info.get("release_date") and cache_date:
            info = dict(info)
            info["release_date"] = cache_date
        official = None
        cache = os.path.join(HERE, "..", "set_cache", f"{sid}.json")
        if os.path.exists(cache):
            try:
                with open(cache, encoding="utf-8") as f:
                    official = json.load(f).get("cardCount", {}).get("official")
            except Exception:
                official = None
        if not official:
            dens = [str(cards[d].get("code", "")).split("/")[1] for d in owned_dex if "/" in str(cards[d].get("code", ""))]
            official = int(dens[0]) if dens and str(dens[0]).isdigit() else None
        denom = f"{int(official):03d}" if official else ""
        slots = []
        main = list(db[sid]["cards"])
        for c in sorted(main, key=lambda c: _num_key(c.get("localId"))):
            lid = str(c.get("localId"))
            dex_ids = [int(x) for x in (c.get("dexId") or []) if 1 <= int(x) <= TOTAL]
            dex = dex_ids[0] if dex_ids else None
            shown = lid.zfill(3) if lid.isdigit() else lid
            code = f"{shown}/{denom}" if denom and lid.isdigit() else shown
            slot = {"code": code, "key": _norm_code(lid), "dex": dex, "name": (names.get(dex) if dex else None) or c.get("name") or (f"#{dex}" if dex else lid), "cat": c.get("category") or ""}
            img = _booster_img(sid, slot["key"])
            if img:
                slot["img"] = img
            price = booster_card_price(sid, slot["key"])
            if price is not None:
                slot["price"] = price
            slots.append(slot)
        for sub_id, prefix in BOOSTER_SUBSETS.get(sid, []):
            sub_cards = db.get(sub_id, {}).get("cards", [])
            sub = list(sub_cards)
            sub_den = f"{len(sub_cards):03d}"
            for c in sorted(sub, key=lambda c: _num_key(c.get("localId"))):
                lid = str(c.get("localId"))
                dex_ids = [int(x) for x in (c.get("dexId") or []) if 1 <= int(x) <= TOTAL]
                dex = dex_ids[0] if dex_ids else None
                label = (prefix + lid) if prefix else lid
                code = f"{label}/{sub_den}" if prefix else label
                slot = {"code": code, "key": _norm_code(label), "dex": dex, "name": c.get("name") or (names.get(dex) if dex else None) or label, "sub": True, "cat": c.get("category") or ""}
                img = _booster_img(sid, slot["key"])
                if img:
                    slot["img"] = img
                price = booster_card_price(sid, slot["key"])
                if price is not None:
                    slot["price"] = price
                slots.append(slot)
        packs = []
        pdir = os.path.join(PACK_ART_DIR, sid)
        if os.path.isdir(pdir):
            files = sorted([f for f in os.listdir(pdir) if f.endswith(".webp")], key=lambda f: (len(f), f))
            for f in files:
                packs.append({"src": f"packs/{sid}/{f}", "kind": "compilation" if sid in PACK_COMPILATION else "pack"})
        price_info = booster_pack_price(sid)
        rec = {
            "id": sid,
            "name": set_name,
            "series": info.get("series") or "",
            "kind": info.get("kind") or "",
            "released": BOOSTER_RELEASE_DATES.get(sid) or info.get("release_date") or "",
            "owned": len(owned_dex),
            "slots": len(slots),
            "packs": packs,
            "cards": slots,
        }
        if price_info:
            if price_info.get("packPrice") is not None:
                rec["packPrice"] = price_info["packPrice"]
            if price_info.get("packUrl"):
                rec["packUrl"] = price_info["packUrl"]
            if price_info.get("productName"):
                rec["packProduct"] = price_info["productName"]
        out.append(rec)
    # Newest release first; same-day sets alphabetical by name.
    out.sort(key=lambda s: s["name"].lower())
    out.sort(key=lambda s: s["released"] or "", reverse=True)
    return out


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
    # exact TCG card images: include only cards whose optimized image exists in site/cards/
    cards = {}
    card_order = []   # order the cards were logged in cards.json (oldest first)
    if os.path.exists(CARDS_JSON):
        with open(CARDS_JSON, encoding="utf-8") as f:
            for k, v in json.load(f).items():
                d = int(k)
                if v.get("card_id") and os.path.exists(os.path.join(SITE_CARDS, f"{d}.webp")):
                    cards[d] = v
                    card_order.append(d)
    prices, pmeta = {}, {}
    if os.path.exists(PRICES_JSON):
        with open(PRICES_JSON, encoding="utf-8") as f:
            pmeta = json.load(f)
        prices = pmeta.get("cards") or {}
    entries = []
    for d in range(1, TOTAL + 1):
        e = {"n": d, "name": names.get(d) or f"#{d}", "owned": by_dex[d] == "owned"}
        if d in SPECIAL and e["owned"]:
            e.update(SPECIAL[d])
        c = cards.get(d)
        if c and e["owned"] and e.get("style") != "halfway":
            e["card"] = f"cards/{d}.webp"
            e["code"] = c.get("code")
            if c.get("set_name"):
                e["set"] = c["set_name"]
        if d in PERSONAL_NOTES:
            e["pnote"] = PERSONAL_NOTES[d]
        pr = prices.get(str(d))
        if pr and "card" in e and pr.get("market_usd") is not None:
            e["price"] = round(float(pr["market_usd"]), 2)
            if c.get("card_name"):
                e["cardName"] = c["card_name"]
            if pr.get("variant"):
                e["priceVar"] = pr["variant"]
            if pr.get("url"):
                e["tcgUrl"] = pr["url"]
        entries.append(e)
    owned = sum(e["owned"] for e in entries)
    data = {"title": "Pokémon National Pokédex Binder", "total": TOTAL, "owned": owned,
            "missing": TOTAL - owned, "perPage": 16, "pokemon": entries}
    # regions with completion counts
    regions = []
    for name, a, b in REGIONS:
        sub = entries[a - 1:b]
        regions.append({"name": name, "from": a, "to": b, "owned": sum(x["owned"] for x in sub),
                        "total": len(sub), "missing": sum(not x["owned"] for x in sub)})
    data["regions"] = regions
    # recently logged exact TCG cards (newest first)
    logged = [d for d in reversed(card_order) if "card" in entries[d - 1]]
    data["recent"] = logged
    # best packs to buy: top modern sets by P(at least one missing species)
    if os.path.exists(PACKS_JSON):
        with open(PACKS_JSON, encoding="utf-8") as f:
            pa = json.load(f)
        packs = []
        for sid in pa.get("ranking_modern_all_by_p", [])[:TOP_PACKS]:
            s = pa["sets"][sid]
            packs.append({"id": sid, "name": s["set_name"], "series": s.get("series"), "kind": s.get("kind"),
                          "p": round(s["p_at_least_one_new"], 4),
                          "avg": round(s["expected_new_cards_per_pack"], 2),
                          "missing": s["missing_species_in_set"]})
        gap = max(regions, key=lambda r: r["missing"])
        data["packs"] = {"top": packs, "ranking": "modern sets by chance of at least one missing Pokémon",
                         "gap": {"name": gap["name"], "missing": gap["missing"]}}
    # TCGplayer pricing summary
    if pmeta:
        priced = [e for e in entries if e.get("price") is not None]
        logged_exact = [e for e in entries if "card" in e]
        threshold = float(pmeta.get("threshold_usd", 20.0))

        def brief(e):
            b = {"dex": e["n"], "name": e.get("cardName") or e["name"], "set_name": e.get("set"), "card_code": e.get("code"),
                 "market_usd": e["price"], "variant": e.get("priceVar")}
            if e.get("tcgUrl"):
                b["url"] = e["tcgUrl"]
            return b
        by_value = sorted(priced, key=lambda e: (-e["price"], e["n"]))
        data["pricing"] = {
            "source": pmeta.get("source", "TCGplayer"),
            "total": round(sum(e["price"] for e in priced), 2),
            "priced": len(priced),
            "logged": len(logged_exact),
            "updatedAt": pmeta.get("updated_at"),
            "updatedLabel": pmeta.get("updated_label"),
            "threshold": threshold,
            "packsForTrade": pmeta.get("packs_for_trade", 2),
            "topCards": [brief(e) for e in by_value[:TOP_VALUE]],
            "aboveThreshold": [brief(e) for e in by_value if e["price"] >= threshold],
        }
    # affordable Standard-legal booster packs (possible packs to open)
    std_path = os.path.join(HERE, "..", "standard_packs.json")
    if os.path.exists(std_path):
        with open(std_path, encoding="utf-8") as f:
            sp = json.load(f)
        logged_now = {}
        for e in entries:
            if e.get("owned") and e.get("card") and e.get("set"):
                rec = logged_now.setdefault(e["set"], {"count": 0, "value": 0.0})
                rec["count"] += 1
                rec["value"] += float(e.get("price") or 0)
        def pack_row(r):
            lg = logged_now.get(r["name"], {"count": 0, "value": 0.0})
            return {
                "id": r["id"], "name": r["name"], "price": r["price"],
                "species": r["species"], "missing": r["missing"],
                "missingList": r.get("missingList") or [],
                "p": r["p"], "avg": r["avg"],
                "logged": lg["count"], "loggedValue": round(lg["value"], 2),
                "kind": r.get("kind"), "regulation": r.get("regulation"),
            }
        data["standardPacks"] = {
            "cap": sp.get("cap", 9.0),
            "capNote": sp.get("capNote"),
            "source": sp.get("source"),
            "generated": sp.get("generated"),
            "included": [pack_row(r) for r in sp.get("included", [])],
            "excluded": [pack_row(r) for r in sp.get("excluded", [])],
        }
    # Booster Pack view: all 26 cheapest-path sets + affordable Standard sets not on the path
    bs_path = os.path.join(HERE, "..", "booster_sets.json")
    if os.path.exists(bs_path):
        with open(bs_path, encoding="utf-8") as f:
            bs = json.load(f)
        logged_bs = {}
        for e in entries:
            if e.get("owned") and e.get("card") and e.get("set"):
                rec = logged_bs.setdefault(e["set"], {"count": 0, "value": 0.0})
                rec["count"] += 1
                rec["value"] += float(e.get("price") or 0)
        rows = []
        for r in bs.get("sets", []):
            lg = logged_bs.get(r["name"], {"count": 0, "value": 0.0})
            rows.append({
                "id": r["id"], "name": r["name"], "price": r.get("price"),
                "species": r.get("species"), "missing": r.get("missing"),
                "missingList": r.get("missingList") or [],
                "p": r.get("p"), "avg": r.get("avg"),
                "pathStep": r.get("pathStep"), "marginalNew": r.get("marginalNew"),
                "logged": lg["count"], "loggedValue": round(lg["value"], 2),
                "affordableStandard": bool(r.get("affordableStandard")),
                "pSetCard": r.get("pSetCard"),
                "totalCards": r.get("totalCards"),
                "loggedSetCards": r.get("loggedSetCards"),
            })
        data["boosterSets"] = {
            "generated": bs.get("generated"),
            "source": bs.get("source"),
            "pathSets": bs.get("pathSets"),
            "pathCostOnePackEach": bs.get("pathCostOnePackEach"),
            "sets": rows,
        }
    # Booster Packs section: every booster set he owns at least one logged card from.
    # Each set lists every Pokemon card in official set-number order (trainers/energy skipped),
    # plus gallery / shiny vault / Classic Collection Pokemon that can come from its packs.
    data["boosterBinders"] = build_booster_binders(entries, cards)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)
    print(f"data.json: {TOTAL} entries, {owned} owned, {TOTAL - owned} missing, {sum(1 for e in entries if 'card' in e)} with TCG card images, "
          f"{len(data.get('packs', {}).get('top', []))} pack rankings, {len(logged)} logged cards"
          + (f", {data['pricing']['priced']}/{data['pricing']['logged']} priced, binder value ${data['pricing']['total']:.2f}" if "pricing" in data else "")
          + f" ({time.time() - t0:.3f}s)")

if __name__ == "__main__":
    main()
