"""Instagram-post 'De kijk van Ronald' (ontwerp A met logo, gekozen door Ronald 9-12).

Voor elk event met een `take` (Ronalds eigen woorden) een 1080x1350 .jpg + .txt + .ts in social/posts/.
- Plaatje: korte quote = `take_short` als die er is, anders de laatste zin(nen) van de take (max ±190 tekens).
- Caption: de hele take + wedstrijd, tijd, zender + vraag 'Eens of oneens?'.
- Tijdstip (.ts): 3 uur voor de start, nooit eerder dan 45 min na nu; max 2 kijk-posts per dag (grootste eerst).
- Alleen Instagram (Zapier leest feed.xml); TikTok krijgt alleen video's.

Gebruik:  python social/take_post.py auto [YYYY-MM-DD]   (alle events met take op die dag en de dag erna, zonder post)
          python social/take_post.py <event-id>          (één event, voorbeeld/handmatig)
"""
import re
import sys
import time
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import captions  # noqa: E402
import reels_extra as rx  # noqa: E402
from take_ideas import BASE, BRAND, me_variant  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "social" / "posts"
MAX_PER_DAY = 2
BIG = {"Nederland": 3, "Ajax": 2, "Feyenoord": 2, "PSV": 2, "WK darts": 2, "AZ": 1, "Twente": 1}


def short_quote(e, limit=190):
    if e.get("take_short"):
        return e["take_short"]
    zinnen = [z.strip() for z in re.split(r"(?<=[.!?])\s+", e["take"].strip()) if z.strip()]
    q = zinnen[-1]
    for z in reversed(zinnen[:-1]):
        if len(z) + len(q) + 1 > limit:
            break
        q = z + " " + q
    return q if len(q) <= limit + 60 else q[:limit].rsplit(" ", 1)[0] + "…"


def html(e):
    home, _, away = e["title"].partition(" – ")
    title = f"{home} – {away}" if away else e["title"]
    comp = (e.get("round") or "").split(",")[0] or {"voetbal": "Oranje", "leeuwinnen": "Leeuwinnen"}.get(e["sport"], "")
    tv = e.get("tv_detail") or rx.TV.get(e.get("broadcaster"), "")
    fl = rx.free_line(e)
    tvline = tv + (f" · {fl[0].lower() + fl[1:]}" if fl and "gratis" in fl.lower() and "gratis" not in tv.lower() else "")
    q = short_quote(e)
    size = 66 if len(q) < 130 else 58 if len(q) < 170 else 52
    day = f"{rx.DAG[e['dt'].weekday()].upper()} {e['dt'].day} {rx.MONTHS[e['dt'].month - 1][:3].upper()}"
    return BASE + f"""<div style="position:absolute;right:-260px;top:-260px;width:760px;height:760px;border-radius:50%;border:60px solid rgba(255,106,19,.13)"></div>
<div style="position:absolute;left:72px;top:80px">{me_variant('logo')}</div>
<div style="position:absolute;left:72px;right:72px;top:300px">
<div style="font:800 260px/0.7 B;color:#FF6A13">“</div>
<div style="font:700 {size}px/1.2 I;margin-top:10px">{escape(q)}</div></div>
<div style="position:absolute;left:72px;right:72px;bottom:150px;border-top:3px solid #2A3A52;padding-top:30px;display:flex;justify-content:space-between;align-items:flex-end;gap:30px">
<div style="min-width:0"><div class=k>{escape(comp)}</div><div style="font:800 {64 if len(title) < 26 else 52}px B;margin-top:6px">{escape(title)}</div><div style="font:500 28px I;color:#C9D1DD;margin-top:4px">{escape(tvline)}</div></div>
<div style="background:#FF6A13;color:#0E1A2B;border-radius:22px;padding:14px 26px;text-align:center;flex:none"><div style="font:700 26px B;letter-spacing:2px">{day}</div><div style="font:800 76px/1 B">{e['dt']:%H:%M}</div></div></div>
{BRAND}"""


def caption(e):
    tv = e.get("tv_detail") or rx.TV.get(e.get("broadcaster"), "")
    return (f"🗣️ De kijk van Ronald: {e['title']}\n\n{e['take']}\n\n"
            f"{captions.emoji(e)} {rx.DAYS[e['dt'].weekday()].capitalize()} {e['dt'].day} {rx.MONTHS[e['dt'].month - 1]}, {e['dt']:%H:%M} · 📺 {tv}\n\n"
            "Eens of oneens? Zeg het in de comments 👇\nAlle tijden en zenders: link in bio\n\n"
            + rx.tags("#dekijkvanronald", captions.tagline([e])))


def make(e, ts):
    from playwright.sync_api import sync_playwright
    name = f"kijk-{e['id']}"
    tmp = POSTS / f"_{name}.html"
    tmp.write_text(html(e), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.goto(tmp.as_uri())
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(POSTS / f"{name}.jpg"), type="jpeg", quality=90)
        b.close()
    tmp.unlink()
    (POSTS / f"{name}.txt").write_text(caption(e), encoding="utf-8")
    (POSTS / f"{name}.ts").write_text(str(int(ts.timestamp())))
    print("gemaakt:", name, ts.isoformat())


def auto(day):
    now = datetime.now(rx.NL)
    evs = [e for e in rx.load_events() if e.get("take") and e["dt"].date() in (day, day + timedelta(days=1)) and e["dt"] > now
           and not (POSTS / f"kijk-{e['id']}.jpg").exists()]
    per_day = {}
    for f in POSTS.glob("kijk-*.ts"):
        d = datetime.fromtimestamp(int(f.read_text()), rx.NL).date()
        per_day[d] = per_day.get(d, 0) + 1
    evs.sort(key=lambda e: (-max([w for b, w in BIG.items() if b in e["title"]] or [0]), e["dt"]))
    for e in evs:
        ts = max(e["dt"] - timedelta(hours=3), now + timedelta(minutes=45))
        if ts >= e["dt"] - timedelta(minutes=30) or per_day.get(ts.date(), 0) >= MAX_PER_DAY:
            continue
        make(e, ts)
        per_day[ts.date()] = per_day.get(ts.date(), 0) + 1


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "auto"
    if arg == "auto":
        auto(datetime.fromisoformat(sys.argv[2]).date() if len(sys.argv) > 2 else datetime.now(rx.NL).date())
    else:
        e = next(e for e in rx.load_events() if e["id"] == arg)
        make(e, max(e["dt"] - timedelta(hours=3), datetime.now(rx.NL) + timedelta(minutes=45)))
