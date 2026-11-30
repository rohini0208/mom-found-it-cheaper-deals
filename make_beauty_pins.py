"""Curated "worth it? / skip" beauty pins in the v2 verdict-panel layout, rendered HTML->PNG with REAL product photos.

Layout (the design Rohini approved, pin_skincare_v2): kicker + headline on cream, a hero band of the real product
photos, then a verdict panel listing each item ranked: product name, Amazon list price struck through + now price,
BUY/SKIP chip. Mia footer + Associates disclosure + #AD pill.

Accuracy gate (same spirit as posts/videos): an item renders ONLY when its price is real and fresh -
product_meta.json has now + list for the ASIN and was checked < MAX_AGE_H hours ago. Items failing the gate are
dropped; a theme with < MIN_ITEMS surviving is skipped (never a half-empty panel). BUY/SKIP verdicts are EDITORIAL
and come only from data/curated_lists.json (Rohini's own call) - never auto-generated.

Input   : data/curated_lists.json   (see _EXAMPLE below for shape)
Needs   : photos/<ASIN>.jpg (Lenovo run), data/product_meta.json (Lenovo run), fonts/, brand/mia_avatar_circle_240.png
Output  : pins/<ET date>/beauty_<theme>.png  +  pins/<ET date>/beauty_pins.csv  (Pinterest bulk-upload columns)
Run (on the Lenovo, where photos + META + Chromium exist):  python make_beauty_pins.py
"""
import utf8_io  # noqa: F401  (first import: UTF-8 text IO so Windows cp1252 can't crash on emoji)
import base64
import csv
import html as html_
import json
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent
SITE = "https://momfounditcheaper.com/"
BOARD = "Mom-Approved Finds"
MAX_AGE_H = 36          # a price older than this is stale -> item dropped
MIN_ITEMS = 3           # fewer than this surviving the gate -> skip the whole theme
W, H = 1000, 1500

_EXAMPLE = {
    "skincare": {
        "kicker": "VIRAL · TIKTOK · IG · YOUTUBE", "cream": "#f6ecdd",
        "h1": "Viral skincare<br>under $20 — <em>worth it?</em>",
        "sub": "I bought the hyped ones so you don't waste money.",
        "cta": "Full list → comments",
        "items": [{"asin": "B00949CTQQ", "verdict": "BUY", "name": "The Ordinary Niacinamide"}]
    }
}


def _et_now():
    return datetime.now(ZoneInfo("America/New_York"))


def _load(p, default):
    try:
        return json.loads((ROOT / p).read_text())
    except Exception:
        return default


META = _load("data/product_meta.json", {})
OUT = ROOT / "pins" / _et_now().date().isoformat()


def _num(p):
    m = re.search(r"\d[\d,]*\.?\d*", p or "")
    return float(m.group().replace(",", "")) if m else None


def clean_name(alt):
    s = re.sub(r"[​‌‍﻿]", "", alt or "")
    s = re.sub(r"\b(?=[A-Z0-9-]{5,}\b)(?=[A-Z0-9-]*\d)[A-Z0-9-]+\b", "", s)
    return re.sub(r"\s{2,}", " ", s).strip(" ,-")


def checked_stamp(asins):
    ts = [META.get(a, {}).get("checked") or 0 for a in asins]
    ts = [t for t in ts if t]
    if not ts:
        return _et_now().strftime("%b %d").replace(" 0", " ")
    t = datetime.fromtimestamp(max(ts), ZoneInfo("America/New_York"))
    return t.strftime("%b %d, %I:%M %p ET").replace(" 0", " ")


def price_for(asin):
    """(now, was, checked_ok) from META, or None when the price is missing or stale. The accuracy gate."""
    m = META.get(asin, {})
    now, was, checked = m.get("now"), m.get("list"), m.get("checked")
    if not (now and was and checked):
        return None
    if (time.time() - checked) > MAX_AGE_H * 3600:
        return None
    if not (_num(now) and _num(was)):
        return None
    return now, was


def _b64(path, mime):
    try:
        return f"data:{mime};base64," + base64.b64encode((ROOT / path).read_bytes()).decode()
    except Exception:
        return ""


def _photo_uri(asin):
    p = ROOT / "photos" / f"{asin}.jpg"
    if not p.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()


FONT_INTER = _b64("fonts/Inter.ttf", "font/ttf")
FONT_PLAYFAIR = _b64("fonts/PlayfairDisplay.ttf", "font/ttf")
MIA = _b64("brand/mia_avatar_circle_240.png", "image/png")

TPL = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:MFInter;src:url({inter})}}
@font-face{{font-family:MFPlay;src:url({play})}}
*{{margin:0;box-sizing:border-box}}
body{{width:1000px;height:1500px;position:relative;overflow:hidden;font-family:MFInter,sans-serif;color:#1f1a2e;background:{cream}}}
.kick{{position:absolute;top:40px;left:56px;display:flex;align-items:center;gap:12px}}
.kline{{width:44px;height:3px;background:#b98a4e}}
.kick span{{font-weight:900;font-size:16px;letter-spacing:.2em;color:#b98a4e}}
.ad{{position:absolute;top:34px;right:40px;background:#1f1a2e;color:#fff;font-weight:900;font-size:15px;padding:7px 13px;border-radius:999px}}
h1{{position:absolute;top:74px;left:54px;right:56px;font-family:MFPlay,serif;font-weight:900;font-size:72px;line-height:.95}}
h1 em{{font-style:italic;color:#bd7d7d}}
.sub{{position:absolute;top:262px;left:56px;right:150px;font-size:22px;font-weight:700;color:#7a6c63}}
.band{{position:absolute;top:322px;left:40px;right:40px;height:690px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:20px}}
.cellimg{{background:#fffdfa;border-radius:24px;display:flex;align-items:center;justify-content:center;overflow:hidden;box-shadow:0 10px 26px rgba(120,90,60,.14);border:1px solid #efe2d4}}
.cellimg img{{max-width:86%;max-height:86%;object-fit:contain}}
.panel{{position:absolute;left:40px;right:40px;bottom:40px;background:#fffdfa;border-radius:28px;padding:22px 30px 18px;box-shadow:0 20px 44px rgba(120,90,60,.22);border:1px solid #efe2d4}}
.ptitle{{font-weight:900;font-size:16px;letter-spacing:.14em;color:#b98a4e;margin-bottom:8px}}
.row{{display:flex;align-items:center;gap:14px;padding:10px 0;border-top:1px solid #f0e7da}}
.row:first-of-type{{border-top:none}}
.rank{{width:32px;height:32px;border-radius:50%;background:#1f1a2e;color:#fff;font-weight:900;font-size:16px;display:flex;align-items:center;justify-content:center;flex:none}}
.nm{{font-weight:800;font-size:23px;color:#1f1a2e;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.prc{{margin-left:auto;display:flex;align-items:baseline;gap:9px;flex:none}}
.was{{font-size:20px;color:#b0a49c;font-weight:800;text-decoration:line-through}}
.now{{font-family:MFPlay,serif;font-weight:900;font-size:32px;color:#3a2c12}}
.v{{font-weight:900;font-size:14px;padding:6px 14px;border-radius:999px;flex:none;width:66px;text-align:center}}
.buy{{background:#2f7d4f;color:#fff}}.skip{{background:#c0392b;color:#fff}}
.bar{{display:flex;align-items:center;gap:12px;margin-top:14px;padding-top:14px;border-top:2px solid #f0e7da}}
.mia{{width:44px;height:44px;border-radius:50%;flex:none;object-fit:cover}}
.miafb{{width:44px;height:44px;border-radius:50%;background:linear-gradient(135deg,#e7bcbc,#cfe0d4);flex:none;display:flex;align-items:center;justify-content:center;font-weight:900;color:#5a463f;font-size:20px}}
.proof{{font-weight:800;font-size:16px;color:#1f1a2e}}.proof span{{display:block;font-size:13px;color:#8a7d76;font-weight:700}}
.btn{{margin-left:auto;background:#bd7d7d;color:#fff;font-weight:900;font-size:17px;padding:13px 20px;border-radius:999px;white-space:nowrap}}
.disc{{position:absolute;left:54px;right:54px;bottom:14px;font-size:11px;color:#9a8f88;font-weight:700}}
</style></head><body>
<div class="kick"><div class="kline"></div><span>{kicker}</span></div>
<div class="ad">#AD</div>
<h1>{h1}</h1>
<div class="sub">{sub}</div>
<div class="band">{cells}</div>
<div class="panel"><div class="ptitle">THE VERDICT · REAL AMAZON PRICES · {stamp}</div>{rows}
  <div class="bar">{mia}<div class="proof">✓ Checked on Amazon today<span>momfounditcheaper.com · we say skip when it's a skip</span></div><div class="btn">{cta}</div></div></div>
<div class="disc">#ad · As an Amazon Associate I earn from qualifying purchases. Prices change — tap for today's.</div>
</body></html>"""


def _esc(s):
    return html_.escape(s or "")


def build_items(spec):
    """Resolve each curated ASIN to (photo_uri, name, now, was, verdict), dropping any that fail the price gate."""
    out = []
    for it in spec.get("items", []):
        asin = it.get("asin", "")
        pr = price_for(asin)
        photo = _photo_uri(asin)
        if not pr or not photo:
            continue
        now, was = pr
        if not (_num(was) and _num(now) and _num(was) > _num(now)):
            was = ""                                       # only strike a genuinely-higher list price; never show was <= now
        name = it.get("name") or clean_name(META.get(asin, {}).get("title")) or ""
        if not name:
            continue
        verdict = "SKIP" if str(it.get("verdict", "BUY")).upper() == "SKIP" else "BUY"
        out.append((photo, name, now, was, verdict, asin))
    return out


def render(theme, spec, items):
    cells = "".join(f'<div class="cellimg"><img src="{ph}"></div>' for ph, *_ in items[:4])
    while cells.count("cellimg") < 4:                       # pad grid so no empty hole (shouldn't happen: MIN_ITEMS>=3)
        cells += '<div class="cellimg"></div>'
    rows = []
    for i, (_ph, name, now, was, verdict, _a) in enumerate(items, 1):
        vc = "skip" if verdict == "SKIP" else "buy"
        wsp = f'<span class="was">{_esc(was)}</span>' if was else ""
        rows.append(f'<div class="row"><div class="rank">{i}</div><div class="nm">{_esc(name)}</div>'
                    f'<div class="prc">{wsp}<span class="now">{_esc(now)}</span></div>'
                    f'<div class="v {vc}">{verdict}</div></div>')
    mia = f'<img class="mia" src="{MIA}">' if MIA else '<div class="miafb">M</div>'
    stamp = checked_stamp([a for *_, a in items])
    html = TPL.format(inter=FONT_INTER, play=FONT_PLAYFAIR, cream=spec.get("cream", "#f6ecdd"),
                      kicker=_esc(spec.get("kicker", "VIRAL BEAUTY")), h1=spec.get("h1", theme.title()),
                      sub=_esc(spec.get("sub", "")), cells=cells, rows="".join(rows),
                      cta=_esc(spec.get("cta", "Full list → comments")), stamp=_esc(stamp), mia=mia)
    return html


def _png(html, out_png):
    from playwright.sync_api import sync_playwright
    tmp = out_png.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        pg.goto(tmp.resolve().as_uri(), wait_until="networkidle")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(out_png))
        b.close()
    tmp.unlink(missing_ok=True)


def main():
    lists = _load("data/curated_lists.json", None)
    if not lists:
        print("no data/curated_lists.json - create it (editorial BUY/SKIP). Example shape:")
        print(json.dumps(_EXAMPLE, indent=2))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    pub = f"{SITE}pins/{OUT.name}/"
    rows = []
    for theme, spec in lists.items():
        items = build_items(spec)
        if len(items) < MIN_ITEMS:
            print(f"skip {theme}: only {len(items)} items passed the price gate (need {MIN_ITEMS})")
            continue
        out_png = OUT / f"beauty_{theme}.png"
        _png(render(theme, spec, items), out_png)
        stamp = checked_stamp([a for *_, a in items])
        plain = re.sub("<[^>]+>", " ", spec.get("h1", theme)).strip()
        rows.append({"Title": f"{plain} — verified on Amazon {stamp.split(',')[0]}",
                     "Media URL": pub + out_png.name, "Pinterest board": BOARD, "Thumbnail": "",
                     "Description": f"#ad {plain} \U0001F447 Honest buy/skip, each price read on Amazon {stamp}. "
                                    f"Tap for today's price. As an Amazon Associate I earn from qualifying purchases.",
                     "Link": f"{SITE}#{theme}", "Publish date": "",
                     "Keywords": f"{theme} amazon finds, viral beauty, worth it or skip, budget beauty, tiktok made me buy it"})
        print(f"beauty_{theme}: {len(items)} items -> {out_png.name}")
    if rows:
        with open(OUT / "beauty_pins.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"])
            w.writeheader()
            w.writerows(rows)
        print(f"beauty pins: {len(rows)} -> {OUT}")


if __name__ == "__main__":
    main()
