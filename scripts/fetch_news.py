#!/usr/bin/env python3
"""Ambil berita terbaru tentang NZF, amonia marine fuel, dan bridge fuel.

Sumber: Google News RSS (gratis, tanpa API key). Hanya pakai library standar Python,
jadi bisa langsung jalan di GitHub Actions tanpa pip install.

Setiap berita diberi tag otomatis:
  - risks     : R1..R8 berdasarkan kata kunci di data/dashboard.json
  - papers    : Q1..Q4 (pertanyaan kajian lanjutan) yang terdampak
  - signal    : pos / neg / neu terhadap jalur amonia
  - score     : skor relevansi (jumlah kata kunci yang cocok)

Jalankan:  python scripts/fetch_news.py
"""
import email.utils
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "data" / "dashboard.json"
OUT = ROOT / "data" / "news.json"

KEEP_DAYS = 180
MAX_ITEMS = 400
MIN_SCORE = 1

QUERIES = [
    # (query, bahasa)
    ('"Net-Zero Framework" IMO', "en"),
    ("MEPC greenhouse gas shipping", "en"),
    ('"GHG fuel intensity" OR "GFI" IMO shipping', "en"),
    ('"ammonia bunkering"', "en"),
    ('"ammonia-fuelled" OR "ammonia-fueled" vessel', "en"),
    ('"green ammonia" price OR offtake', "en"),
    ('"blue ammonia" shipping OR fuel', "en"),
    ('"LNG bunkering" OR "LNG-fuelled" ship', "en"),
    ('"methanol-fuelled" OR "methanol bunkering"', "en"),
    ('"marine biofuel" OR "bio-bunker"', "en"),
    ('"FuelEU Maritime" OR "EU ETS" shipping', "en"),
    ("ammonia leak ship OR terminal", "en"),
    ("Indonesia ammonia shipping OR bunkering", "en"),
    ("amonia bahan bakar kapal", "id"),
    ("hidrogen amonia Indonesia peta jalan", "id"),
    ("Pertamina biofuel kapal", "id"),
    ("B50 biodiesel kapal", "id"),
    ("dekarbonisasi pelayaran Indonesia", "id"),
    ("Pertamina amonia hijau", "id"),
]

# Sinyal terhadap jalur amonia sebagai marine fuel
NEG = [
    "delay", "postpone", "defer", "adjourn", "oppose", "opposition", "stall", "fail",
    "cancel", "scrap", "withdraw", "leak", "explosion", "incident", "fatal", "toxic",
    "setback", "slump", "fall", "decline", "uncertain", "ditunda", "tertunda", "batal",
    "kebocoran", "menolak", "gagal", "turun",
]
POS = [
    "adopt", "approve", "agreement", "milestone", "first", "launch", "order", "delivered",
    "delivery", "completed", "fid", "final investment", "bunkered", "certif", "contract",
    "offtake", "pilot", "disetujui", "diadopsi", "pertama", "resmi", "kontrak", "uji coba",
]

# Pertanyaan kajian yang terdampak oleh tiap risiko
RISK_TO_PAPER = {
    "R1": ["Q1", "Q2"], "R2": ["Q4"], "R3": ["Q1", "Q4"], "R4": ["Q2"],
    "R5": ["Q2"], "R6": ["Q3"], "R7": ["Q1"], "R8": ["Q3"],
}

# Kata yang membuat berita relevan meskipun tidak cocok kata kunci risiko
CORE = ["ammonia", "amonia", "imo", "mepc", "bunker", "marine fuel", "shipping", "pelayaran", "kapal"]


def feed_url(query, lang):
    q = urllib.parse.quote(query + " when:30d")
    if lang == "id":
        return f"https://news.google.com/rss/search?q={q}&hl=id&gl=ID&ceid=ID:id"
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (NZF-Radar; +github pages)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse_feed(raw, query, lang):
    items = []
    root = ET.fromstring(raw)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)]
        try:
            dt = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            dt = datetime.now(timezone.utc)
        if title and link:
            items.append({"title": title, "url": link, "source": source,
                          "date": dt.astimezone(timezone.utc).strftime("%Y-%m-%d"),
                          "lang": lang, "query": query})
    return items


def norm_key(title):
    return re.sub(r"[^a-z0-9]+", "", title.lower())[:90]


def classify(item, risks):
    text = " " + item["title"].lower() + " "
    tags, score = [], 0
    for r in risks:
        hits = sum(1 for k in r["kw"] if k.lower() in text)
        if hits:
            tags.append(r["id"])
            score += hits
    score += sum(1 for k in CORE if k in text) * 0.5
    # kata negatif diberi bobot lebih: "delays adoption" harus terbaca negatif
    neg = sum(1.5 for k in NEG if k in text)
    pos = sum(1 for k in POS if k in text)
    signal = "neg" if neg > pos else "pos" if pos > neg else "neu"
    papers = sorted({p for t in tags for p in RISK_TO_PAPER.get(t, [])})
    item.update({"risks": tags, "papers": papers, "signal": signal, "score": round(score, 1)})
    return item


def main():
    dash = json.loads(DASH.read_text(encoding="utf-8"))
    risks = dash["risks"]
    old = {"items": []}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))

    fresh, errors = [], []
    for q, lang in QUERIES:
        try:
            fresh += parse_feed(fetch(feed_url(q, lang)), q, lang)
        except Exception as e:  # satu feed gagal tidak menghentikan yang lain
            errors.append(f"{q}: {e}")

    seen, merged = set(), []
    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    # berita kurasi manual (curated) selalu dipertahankan
    for it in old.get("items", []) + fresh:
        key = norm_key(it["title"])
        if key in seen:
            continue
        if not it.get("curated"):
            if it["date"] < cutoff:
                continue
            classify(it, risks)
            if it["score"] < MIN_SCORE:
                continue
        it["id"] = it.get("id") or hashlib.sha1(key.encode()).hexdigest()[:10]
        seen.add(key)
        merged.append(it)

    merged.sort(key=lambda x: (x["date"], x.get("score", 0)), reverse=True)
    curated = [m for m in merged if m.get("curated")]
    auto = [m for m in merged if not m.get("curated")][: MAX_ITEMS - len(curated)]
    out = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fetched": len(fresh),
        "errors": errors[:10],
        "items": sorted(curated + auto, key=lambda x: x["date"], reverse=True),
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK: {len(fresh)} diambil, {len(out['items'])} disimpan, {len(errors)} feed gagal")
    if errors and not fresh:
        sys.exit(1)


if __name__ == "__main__":
    main()
