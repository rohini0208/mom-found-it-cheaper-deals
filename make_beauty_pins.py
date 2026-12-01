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


def _photo_path(asin):
    p = ROOT / "photos" / f"{asin}.jpg"
    return p if p.exists() else None


# ---- editorial hero band: cut each product off its white Amazon background and compose a soft-shadowed flat-lay ----
from PIL import Image, ImageDraw, ImageFilter      # noqa: E402
import numpy as np                                 # noqa: E402

HERO_W, HERO_H = 1000, 700
# per-count placement: (height_px, center_x, center_y, angle_deg). Staggered centers + varied size + slight
# rotation => hand-placed flat-lay, not a grid. Boxes are kept apart (see compose_hero collision guard).
_LAYOUT = {
    3: [(400, 300, 400, -8), (250, 650, 220, 7), (230, 760, 480, -6)],
    4: [(380, 290, 410, -8), (300, 640, 210, 6), (470, 880, 440, -4), (185, 430, 590, 11)],
}
_GAP = 14                                              # min clear space between any two products (px)


def _floodfill_alpha(im, tol):
    """Clear the contiguous near-white background from the 4 corners; keeps white product parts."""
    seed = im.copy()
    for c in [(0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)]:
        try:
            ImageDraw.floodfill(seed, c, (0, 0, 0, 0), thresh=tol)
        except Exception:
            pass
    a = np.asarray(seed)
    bg = (a[:, :, 0] == 0) & (a[:, :, 1] == 0) & (a[:, :, 2] == 0) & (a[:, :, 3] == 0)
    return np.where(bg, 0, 255).astype("uint8")


def _cutout(path, tol=20, crop=None, isolate=None):
    """Isolate the product. Default: white-bg floodfill (perfect for plain pack shots). When `isolate` is
    set (a photo with a prop behind the product, e.g. a plate or a smear), run GrabCut seeded by a centered
    rect `isolate` wide (True -> 0.5) so only the centered product survives. Returns it cropped to its bbox."""
    im = Image.open(path).convert("RGBA")
    if crop:                                               # optional [l,t,r,b] fractions
        l, t, r, b = crop
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    rgb = np.asarray(im.convert("RGB"))
    ff = _floodfill_alpha(im, tol)                         # white-bg removal + fallback mask
    fg = ff
    if isolate:
        try:
            import cv2
            frac = 0.5 if isolate is True else float(isolate)
            w, h = im.width, im.height
            rx = int((0.5 - frac / 2) * w)
            rect = (rx, int(0.02 * h), int(frac * w), int(0.96 * h))   # centered seed around the product
            gmask = np.zeros((h, w), np.uint8)
            cv2.grabCut(rgb, gmask, rect, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 5, cv2.GC_INIT_WITH_RECT)
            g = np.where((gmask == 1) | (gmask == 3), 255, 0).astype("uint8")
            if (g > 0).sum() >= 0.02 * g.size:              # use it only if GrabCut kept a real object
                fg = g & ff
        except Exception:
            fg = ff
    out = Image.fromarray(np.dstack([rgb, fg]), "RGBA")
    bb = out.getbbox()
    return out.crop(bb) if bb else out


def _core_height(png):
    """Height of the actual product, ignoring a flat prop (plate/smear) that shares the cutout.
    Columns dense with opaque pixels = the product body; a wide thin prop has low per-column density."""
    a = np.asarray(png)[:, :, 3] > 0
    col = a.sum(0)
    if col.max() == 0:
        return png.height
    keep = col > 0.35 * col.max()
    rows = np.where(a[:, keep].any(1))[0]
    return int(rows.max() - rows.min() + 1) if rows.size else png.height


def _shadow(png, blur=18, alpha=90, off=(10, 16)):
    a = np.asarray(png)[:, :, 3]
    sh = Image.new("RGBA", (png.width + 80, png.height + 80), (0, 0, 0, 0))
    m = Image.fromarray((a // 255 * alpha).astype("uint8"))
    sh.paste((40, 30, 25, 255), (40 + off[0], 40 + off[1]), m)
    return sh.filter(ImageFilter.GaussianBlur(blur))


def _boxes_overlap(a, b, gap):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def compose_hero(paths, cream="#f6ecdd"):
    cr = tuple(int(cream.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    surf = Image.new("RGBA", (HERO_W, HERO_H), cr + (255,))
    d = ImageDraw.Draw(surf, "RGBA")
    d.ellipse([-80, -200, 500, 360], fill=(252, 233, 224, 150))         # warm blooms for depth
    d.ellipse([640, 360, 1180, 860], fill=(236, 228, 246, 130))
    bg = surf.filter(ImageFilter.GaussianBlur(60))                      # blur so blooms read as soft light, not shapes
    lay = _LAYOUT.get(len(paths), _LAYOUT[4])[:len(paths)]
    placed, boxes = [], []
    for (p, opts), (h, cx, cy, ang) in zip(paths, lay):
        png = _cutout(p, crop=opts.get("crop"), isolate=opts.get("isolate"))
        core = _core_height(png)
        scale = h / core                                   # size by the product core, not the full cutout (prop-safe)
        scale = min(scale, (h * 1.7) / png.height)         # cap so a prop-heavy cutout can't blow past the band
        png = png.resize((max(1, int(png.width * scale)), max(1, int(png.height * scale))))
        png = png.rotate(ang, expand=True, resample=Image.BICUBIC)
        x, y = cx - png.width // 2, cy - png.height // 2                # center on the target point
        box = [x, y, x + png.width, y + png.height]
        while any(_boxes_overlap(box, b, _GAP) for b in boxes) and png.width > 60:  # shrink if it would touch a neighbor
            png = png.resize((int(png.width * .92), int(png.height * .92)))
            x, y = cx - png.width // 2, cy - png.height // 2
            box = [x, y, x + png.width, y + png.height]
        boxes.append(box)
        placed.append((png, (x, y)))
    for png, (x, y) in placed:
        bg.alpha_composite(_shadow(png), (x - 40, y - 40))
    for png, (x, y) in placed:
        bg.alpha_composite(png, (x, y))
    import io
    buf = io.BytesIO()
    bg.convert("RGB").save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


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
.band{{position:absolute;top:310px;left:0;right:0;height:700px}}
.band img{{width:100%;height:100%;object-fit:cover;display:block}}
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
<div class="band"><img src="{hero}"></div>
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
        photo = _photo_path(asin)
        if not pr or not photo:
            continue
        now, was = pr
        if not (_num(was) and _num(now) and _num(was) > _num(now)):
            was = ""                                       # only strike a genuinely-higher list price; never show was <= now
        name = it.get("name") or clean_name(META.get(asin, {}).get("title")) or ""
        if not name:
            continue
        verdict = "SKIP" if str(it.get("verdict", "BUY")).upper() == "SKIP" else "BUY"
        opts = {"crop": it.get("crop"), "isolate": it.get("isolate")}   # optional product-isolation hints
        out.append((photo, name, now, was, verdict, asin, opts))
    return out


def render(theme, spec, items):
    cream = spec.get("cream", "#f6ecdd")
    hero = compose_hero([(it[0], it[6]) for it in items[:4]], cream)
    rows = []
    for i, (_ph, name, now, was, verdict, _a, _c) in enumerate(items, 1):
        vc = "skip" if verdict == "SKIP" else "buy"
        wsp = f'<span class="was">{_esc(was)}</span>' if was else ""
        rows.append(f'<div class="row"><div class="rank">{i}</div><div class="nm">{_esc(name)}</div>'
                    f'<div class="prc">{wsp}<span class="now">{_esc(now)}</span></div>'
                    f'<div class="v {vc}">{verdict}</div></div>')
    mia = f'<img class="mia" src="{MIA}">' if MIA else '<div class="miafb">M</div>'
    stamp = checked_stamp([it[5] for it in items])
    html = TPL.format(inter=FONT_INTER, play=FONT_PLAYFAIR, cream=cream,
                      kicker=_esc(spec.get("kicker", "VIRAL BEAUTY")), h1=spec.get("h1", theme.title()),
                      sub=_esc(spec.get("sub", "")), hero=hero, rows="".join(rows),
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
        stamp = checked_stamp([it[5] for it in items])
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
