"""Drie ontwerpen voor een Instagram-post met 'De kijk van Ronald' (voorbeelden, 1080x1350).

python social/take_ideas.py -> social/reels/kijk-A.png, kijk-B.png, kijk-C.png (niet in git)
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FONTS = (ROOT / "site" / "assets" / "fonts").as_uri()
LOGO = (ROOT / "site" / "assets" / "logo.svg").read_text()
PHOTO = "data:image/jpeg;base64," + base64.b64encode((ROOT / "site" / "assets" / "ronald.jpg").read_bytes()).decode()
OUT = ROOT / "social" / "reels"

M = {"home": "Sint-Truiden", "away": "Ajax", "when": "Donderdag 10 december", "time": "21:00", "tv": "Ziggo Sport · gratis via Ziggo Sport Free",
     "comp": "Conference League",
     "quote": "Ajax mist veel spelers. Het talent staat te trappelen, maar een gelijkspel zou hier een prima resultaat zijn.",
     "verdict": "Gelijkspel", "why": ["Berghuis, Blind, Leonardo, Wijndal en Dolberg ontbreken", "Sint-Truiden is nog ongeslagen", "Met een punt staat Ajax er prima voor"]}

BASE = f"""<!doctype html><meta charset=utf-8><style>
@font-face{{font-family:B;font-weight:800;src:url({FONTS}/barlow-condensed-latin-800-normal.woff2)}}
@font-face{{font-family:B;font-weight:700;src:url({FONTS}/barlow-condensed-latin-700-normal.woff2)}}
@font-face{{font-family:I;font-weight:500;src:url({FONTS}/inter-latin-500-normal.woff2)}}
@font-face{{font-family:I;font-weight:700;src:url({FONTS}/inter-latin-700-normal.woff2)}}
*{{box-sizing:border-box}} body{{margin:0;width:1080px;height:1350px;background:#0E1A2B;color:#F6F4EF;font-family:I;position:relative;overflow:hidden}}
.brand{{position:absolute;left:72px;bottom:60px;display:flex;align-items:center;gap:14px;font:800 36px B}} .brand svg{{width:54px;height:54px}} .brand i{{font-style:normal;color:#FF6A13}}
.me{{display:flex;align-items:center;gap:22px}} .me img{{width:104px;height:104px;border-radius:50%;border:5px solid #FF6A13;object-fit:cover}}
.me b{{display:block;font:800 44px B;letter-spacing:1px}} .me span{{font:500 26px I;color:#C9D1DD}}
.k{{font:700 34px B;letter-spacing:4px;text-transform:uppercase;color:#FF6A13}}
</style>"""
BRAND = f'<div class=brand>{LOGO}<span>hoelaat<i>begint</i>.nl</span></div>'
ME = f'<div class=me><img src="{PHOTO}"><div><b>DE KIJK VAN RONALD</b><span>maker van hoelaatbegint.nl</span></div></div>'

A = BASE + f"""<div style="position:absolute;right:-260px;top:-260px;width:760px;height:760px;border-radius:50%;border:60px solid rgba(255,106,19,.13)"></div>
<div style="position:absolute;left:72px;top:80px">{ME}</div>
<div style="position:absolute;left:72px;right:72px;top:300px">
<div style="font:800 260px/0.7 B;color:#FF6A13">“</div>
<div style="font:700 66px/1.18 I;margin-top:10px">{M['quote']}</div></div>
<div style="position:absolute;left:72px;right:72px;bottom:150px;border-top:3px solid #2A3A52;padding-top:30px;display:flex;justify-content:space-between;align-items:flex-end">
<div><div class=k>{M['comp']}</div><div style="font:800 64px B;margin-top:6px">{M['home']} – {M['away']}</div><div style="font:500 30px I;color:#C9D1DD;margin-top:4px">{M['tv']}</div></div>
<div style="background:#FF6A13;color:#0E1A2B;border-radius:22px;padding:14px 26px;text-align:center"><div style="font:700 26px B;letter-spacing:2px">DO 10 DEC</div><div style="font:800 76px/1 B">{M['time']}</div></div></div>
{BRAND}"""

B = BASE + f"""<div style="position:absolute;inset:0 0 auto 0;height:520px;background:#FF6A13"></div>
<div style="position:absolute;left:72px;right:72px;top:70px;color:#0E1A2B">
<div style="font:700 34px B;letter-spacing:4px">{M['comp'].upper()} · {M['when'].upper()} · {M['time']}</div>
<div style="font:800 128px/0.95 B;margin-top:24px">{M['home'].upper()}<br><span style="opacity:.55">TEGEN</span> {M['away'].upper()}</div></div>
<div style="position:absolute;left:72px;right:72px;top:470px;background:#F6F4EF;color:#0E1A2B;border-radius:30px;padding:40px 46px;box-shadow:0 20px 60px rgba(0,0,0,.35)">
<div style="font:700 30px B;letter-spacing:4px;color:#C2410C">MIJN VOORSPELLING</div>
<div style="font:800 120px/1 B;margin-top:8px">{M['verdict'].upper()}</div>
<div style="margin-top:24px;font:500 34px/1.45 I">{''.join(f'<div>• {w}</div>' for w in M['why'])}</div></div>
<div style="position:absolute;left:72px;top:1030px">{ME}</div>
<div style="position:absolute;right:72px;top:1050px;text-align:right;font:500 28px/1.4 I;color:#C9D1DD">Eens of oneens?<br><b style="color:#F6F4EF;font:700 30px I">Zeg het in de comments 👇</b></div>
{BRAND}"""

C = BASE + f"""<div style="position:absolute;left:72px;top:80px" class=k>{M['when']} · {M['time']} · {M['comp']}</div>
<div style="position:absolute;left:72px;right:72px;top:150px;display:flex;align-items:center;justify-content:space-between">
<div style="font:800 110px/1 B">{M['home']}</div><div style="font:800 60px B;color:#FF6A13">VS</div><div style="font:800 110px/1 B">{M['away']}</div></div>
<div style="position:absolute;left:72px;right:72px;top:330px;font:500 32px I;color:#C9D1DD">📺 {M['tv']}</div>
<div style="position:absolute;left:72px;right:72px;top:450px;background:#1B2A40;border-radius:40px 40px 40px 8px;padding:50px 52px;border:3px solid #FF6A13">
<div style="font:700 56px/1.3 I">{M['quote']}</div>
<div style="margin-top:30px;display:inline-block;background:#FF6A13;color:#0E1A2B;border-radius:999px;padding:12px 30px;font:800 40px B">VOORSPELLING: {M['verdict'].upper()}</div></div>
<div style="position:absolute;left:72px;top:1050px">{ME}</div>
{BRAND}"""

# Varianten van A zonder foto (wens Ronald 9-12: liever niet met zijn gezicht)
def me_variant(kind):
    if kind == "logo":
        av = f'<div style="width:104px;height:104px;border-radius:50%;background:#FF6A13;display:grid;place-items:center">{LOGO.replace("<svg", "<svg style=\'width:64px;height:64px\'", 1)}</div>'
    elif kind == "R":
        av = '<div style="width:104px;height:104px;border-radius:50%;background:#FF6A13;color:#0E1A2B;display:grid;place-items:center;font:800 72px/1 B">R</div>'
    else:
        av = ('<div style="width:104px;height:104px;border-radius:50%;border:5px solid #FF6A13;display:grid;place-items:center">'
              '<svg viewBox="0 0 24 24" width="54" height="54" fill="none" stroke="#FF6A13" stroke-width="2.2" stroke-linecap="round">'
              '<rect x="9" y="2.5" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3.5M8.5 21.5h7"/></svg></div>')
    return f'<div class=me>{av}<div><b>DE KIJK VAN RONALD</b><span>maker van hoelaatbegint.nl</span></div></div>'


VARIANTS = {f"A-{k}": A.replace(ME, me_variant(k)) for k in ("logo", "R", "mic")}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for name, html in (("A", A), ("B", B), ("C", C), *VARIANTS.items()):
            tmp = OUT / f"_kijk-{name}.html"
            tmp.write_text(html, encoding="utf-8")
            pg.goto(tmp.as_uri())  # file:// zodat de lettertypes laden
            pg.wait_for_timeout(500)
            tmp.unlink()
            pg.screenshot(path=str(OUT / f"kijk-{name}.png"))
        b.close()
    print("klaar:", [str(OUT / f"kijk-{n}.png") for n in "ABC"])
