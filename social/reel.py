"""Instagram-reel (1080x1920 MP4) met de sport van vandaag, in de huisstijl, met tikkende countdown en eigen muziek.

Frame voor frame gerenderd met Playwright (deterministisch) en met ffmpeg samengevoegd.
Muziek: social/music.py (zelf gesynthetiseerd, dus rechtenvrij).
Gebruik: python social/reel.py [A|B|C] [YYYY-MM-DD]
"""
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import music  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "site" / "assets" / "fonts"
FPS = 30
DUR = 12.0
NL = timezone(timedelta(hours=1))  # winter; zomertijd via zoneinfo hieronder
try:
    from zoneinfo import ZoneInfo
    NL = ZoneInfo("Europe/Amsterdam")
except Exception:
    pass
EMOJI = {"clubs": "⚽", "voetbal": "⚽", "leeuwinnen": "\U0001F981", "f1": "\U0001F3CE", "darts": "\U0001F3AF",
         "schaatsen": "⛸", "veldrijden": "\U0001F6B4", "handbal": "\U0001F93E", "hockey": "\U0001F3D1",
         "glory": "\U0001F94A", "ufc": "\U0001F94A", "boksen": "\U0001F94A"}
TV = {"espn": "ESPN", "ziggo": "Ziggo Sport", "viaplay": "Viaplay", "nos": "NOS", "hbo": "HBO Max", "kijk": "KIJK"}
DAYS = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"]
LOGO = (ROOT / "site" / "assets" / "logo.svg").read_text()


BIG = {"voetbal", "leeuwinnen", "f1", "glory", "ufc", "boksen", "handbal"}
TAGS = {"clubs": "#eredivisie", "voetbal": "#oranje", "leeuwinnen": "#leeuwinnen", "f1": "#formule1 #f1", "darts": "#darts",
        "schaatsen": "#schaatsen", "veldrijden": "#veldrijden", "handbal": "#handbal", "hockey": "#hockey",
        "glory": "#glory #kickboksen", "ufc": "#ufc", "boksen": "#boksen"}
SPORTS_OF_DAY = {}
EVENTS_OF_DAY = {}


def today_rows(day):
    ev = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))["events"]
    rows = []
    for e in ev:
        if not e.get("start") or not e.get("nl", True):
            continue
        dt = datetime.fromisoformat(e["start"].replace("Z", "+00:00")).astimezone(NL)
        if dt.date() == day:
            rows.append((dt, EMOJI.get(e["sport"], ""), e["title"], e.get("tv_detail") or TV.get(e.get("broadcaster"), "")))
            SPORTS_OF_DAY.setdefault(day, []).append(e["sport"])
            EVENTS_OF_DAY.setdefault(day, []).append((dt, e))
    return sorted(rows)


def big_day(day, rows):
    """Reel alleen op grote dagen: Oranje/Leeuwinnen, F1, vechtsport, WK darts, of minstens 4 dingen met Nederlanders."""
    sp = set(SPORTS_OF_DAY.get(day, []))
    return bool(sp & BIG) or (day.month in (12, 1) and "darts" in sp) or len(rows) >= 4


def style_for(day):
    """Dagreel: elke dag een ander muziekje (de andere soorten reels hebben hun eigen vaste stijl)."""
    if (day.month, day.day) in ((12, 24), (12, 25), (12, 26), (12, 31), (1, 1)):
        return "kerst"
    return ["hiphop", "vice", "zomer", "spanning"][day.toordinal() % 4]


def caption(day, rows):
    label = f"{DAYS[day.weekday()].capitalize()} {day.day} {MONTHS[day.month - 1]}"
    lines = [f"{label}: zo laat begint de sport met Nederlanders 🧡", ""]
    import captions
    evs = [e for _, e in sorted(EVENTS_OF_DAY.get(day, []), key=lambda x: x[0])]
    lines += [f"{captions.emoji(e)} {dt:%H:%M} · {t}" + (f" ({z})" if z else "") for (dt, _, t, z), e in zip(rows[:8], evs[:8])]
    if len(rows) > 8:
        lines.append(f"+{len(rows) - 8} meer op de site")
    lines += ["", "Welke kijk jij? 👇", "Countdown, zender en agenda-knop per wedstrijd: link in bio.", "", captions.tagline(evs)]
    return "\n".join(lines)


def html(variant, day, rows, first_secs):
    font = lambda f: (FONTS / f).as_uri()
    label = f"{DAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"
    shown = rows[:5]
    items = "".join(
        f"<div class='row' data-i='{i}'><i class='em'>{em}</i><b>{dt:%H:%M}</b><div class='tx'><span class='n'>{escape(t)}</span>"
        f"{f'<span class=z>{escape(z)}</span>' if z else ''}</div></div>" for i, (dt, em, t, z) in enumerate(shown))
    more = f"<div class='more' data-i='{len(shown)}'>+{len(rows) - 5} meer op de site</div>" if len(rows) > 5 else ""
    first = rows[0]
    common = f"""
@font-face{{font-family:B;font-weight:800;src:url({font('barlow-condensed-latin-800-normal.woff2')})}}
@font-face{{font-family:B;font-weight:700;src:url({font('barlow-condensed-latin-700-normal.woff2')})}}
@font-face{{font-family:I;font-weight:400 500;src:url({font('inter-latin-400-normal.woff2')})}}
@font-face{{font-family:I;font-weight:600 700;src:url({font('inter-latin-700-normal.woff2')})}}
@font-face{{font-family:E;src:url({font('noto-emoji-sport.woff2')})}}
*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;font-family:I;overflow:hidden;position:relative}}
.em{{font:normal 60px/1 E;color:#FF6A13;width:72px;text-align:center}}
.row{{display:flex;gap:26px;align-items:center;border-radius:28px;padding:28px 32px;margin-bottom:22px}}
.row b{{font:800 78px/1 B;min-width:185px}}
.n{{display:block;font:700 42px/1.15 I}} .z{{display:block;font:500 32px I;margin-top:6px;opacity:.75}}
.more{{font:600 36px I;padding-left:12px;opacity:.8}}
.cd{{font:800 120px/1 B;letter-spacing:2px;font-variant-numeric:tabular-nums}}
.cdl{{font:700 38px B;letter-spacing:5px;text-transform:uppercase}}
.logo svg{{width:100%;height:100%}}
.wm{{font:800 64px B}} .wm span{{color:#FF6A13}}
.end{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;opacity:0}}
.end .logo{{width:260px;height:260px}} .end .wm{{font-size:120px;margin-top:40px}}
.end p{{font:500 46px/1.4 I;margin-top:30px}}
.end .cta{{margin-top:60px;font:800 66px B;padding:24px 64px;border-radius:999px;text-transform:uppercase}}
.bar{{position:absolute;left:0;bottom:0;height:14px;background:#FF6A13}}
.list .clock{{position:static!important;transform:none!important;margin-top:34px}}
body.compact .row{{padding:18px 28px;margin-bottom:16px}} body.compact .row b{{font-size:66px;min-width:160px}}
body.compact .n{{font-size:36px}} body.compact .z{{font-size:28px}} body.compact .em{{font-size:50px;width:60px}}
body.compact .list{{top:700px!important}} body.compact h1{{font-size:130px!important}}
"""
    if variant == "A":  # Scorebord: navy, oranje kopbalk met logo, grote countdown onderin
        css = """body{background:#0F1A2B;color:#fff}
.top{position:absolute;left:0;right:0;top:0;height:230px;background:#FF6A13;display:flex;align-items:flex-end;padding:0 80px 34px;gap:26px}
.top .logo{width:120px;height:120px}.top .wm{color:#0F1A2B;font-size:84px}.top .wm span{color:#fff}
.head{position:absolute;left:80px;right:80px;top:300px}.kick{font:700 44px B;letter-spacing:6px;color:#FF6A13;text-transform:uppercase}
h1{font:800 150px/.92 B;text-transform:uppercase;margin-top:10px}.date{font:500 44px I;color:#C9D1DD;margin-top:18px}
.list{position:absolute;left:80px;right:80px;top:760px}.row{background:#16243A;border-left:10px solid #FF6A13}.row b{color:#FF6A13}
.clock{position:absolute;left:80px;right:80px;bottom:260px;background:#FF6A13;color:#0F1A2B;border-radius:32px;padding:30px 40px;display:flex;justify-content:space-between;align-items:center}
.end{background:#FF6A13;color:#0F1A2B}.end .wm span{color:#fff}.end .cta{background:#0F1A2B;color:#fff}"""
        top = f"<div class=top><div class=logo>{LOGO}</div><div class=wm>hoelaatbegint<span>.nl</span></div></div>"
        head = f"<div class=head><div class=kick>Sport met Nederlanders</div><h1>Vandaag<br>op tv</h1><div class=date>{label}</div></div>"
        clock = f"<div class=clock><div class=cdl>Eerste start<br>{first[0]:%H:%M}</div><div class=cd id=cd></div></div>"
    elif variant == "B":  # Stopwatch: groot draaiend logo als intro, daarna lijst en countdown-pil
        css = """body{background:radial-gradient(1200px 900px at 50% 0%,#1F3354,#0F1A2B 70%);color:#fff}
.big{position:absolute;left:50%;top:150px;width:300px;height:300px;margin-left:-150px}
.head{position:absolute;left:0;right:0;top:500px;text-align:center}.wm{font-size:72px}
h1{font:800 120px/.95 B;text-transform:uppercase;margin-top:18px}.date{font:500 44px I;color:#C9D1DD;margin-top:14px}
.list{position:absolute;left:70px;right:70px;top:860px}.row{background:#ffffff10;border:2px solid #ffffff22}.row b{color:#FF6A13}
.clock{position:absolute;margin-left:auto;margin-right:auto;width:fit-content;border:4px solid #FF6A13;border-radius:999px;padding:18px 54px;display:flex;gap:30px;align-items:center;white-space:nowrap}
.clock .cd{font-size:96px}.clock .cdl{color:#FF6A13}
.end{background:#0F1A2B;color:#fff}.end .cta{background:#FF6A13;color:#0F1A2B}
#hand{transform-origin:32px 36px}
body.compact .big{width:220px;height:220px;margin-left:-110px;top:120px} body.compact .head{top:370px} body.compact .list{top:690px!important}"""
        top = f"<div class='big logo'>{LOGO.replace('<line x1=\"32\" y1=\"36\" x2=\"32\" y2=\"22\"', '<line id=hand x1=\"32\" y1=\"36\" x2=\"32\" y2=\"22\"', 1)}</div>"
        head = f"<div class=head><div class=wm>hoelaatbegint<span>.nl</span></div><h1>Vandaag op tv</h1><div class=date>{label}</div></div>"
        clock = f"<div class=clock><div class=cdl>Eerste start over</div><div class=cd id=cd></div></div>"
    else:  # C: Oranje: volledig oranje achtergrond, navy kaarten, merknaam groot
        css = """body{background:#FF6A13;color:#0F1A2B}
.stripe{position:absolute;right:-220px;top:-120px;width:760px;height:2400px;background:#ff7f33;transform:rotate(18deg)}
.head{position:absolute;left:80px;right:80px;top:170px}.top{display:flex;gap:22px;align-items:center}.top .logo{width:110px;height:110px}
.wm{font-size:76px}.wm span{color:#fff}
h1{font:800 168px/.9 B;text-transform:uppercase;margin-top:40px;color:#0F1A2B}.date{font:700 46px I;margin-top:18px}
.list{position:absolute;left:80px;right:80px;top:820px}.row{background:#0F1A2B;color:#fff}.row b{color:#FF6A13}.em{color:#FF6A13}
.clock{position:absolute;left:80px;right:80px;bottom:250px;background:#0F1A2B;color:#fff;border-radius:32px;padding:30px 40px;display:flex;justify-content:space-between;align-items:center}
.clock .cdl{color:#FF6A13}
.end{background:#0F1A2B;color:#fff}.end .cta{background:#FF6A13;color:#0F1A2B}"""
        top = "<div class=stripe></div>"
        head = f"<div class=head><div class=top><div class=logo>{LOGO}</div><div class=wm>hoelaatbegint<span>.nl</span></div></div><h1>Vandaag<br>op tv</h1><div class=date>{label}</div></div>"
        clock = f"<div class=clock><div class=cdl>Eerste start<br>{first[0]:%H:%M}</div><div class=cd id=cd></div></div>"
    return f"""<!doctype html><html><head><meta charset=utf-8><style>{common}{css}</style></head><body class="{'compact' if len(shown) >= 4 else ''}">
{top}{head}<div class=list>{items}{more}{clock}</div>
<div class=end><div class=logo>{LOGO}</div><div class=wm>hoelaatbegint<span>.nl</span></div><p>Countdown, zender en<br>agenda-knop per wedstrijd</p><div class=cta>Link in bio</div></div>
<div class=bar></div>
<script>
const ease=x=>1-Math.pow(1-Math.min(Math.max(x,0),1),3);
const T0={first_secs};
const pad=n=>String(n).padStart(2,'0');
window.frame=function(t){{
  const h=document.querySelector('.head'); const a=ease(t/0.8);
  h.style.opacity=a; h.style.transform=`translateY(${{(1-a)*60}}px)`;
  document.querySelectorAll('[data-i]').forEach(el=>{{const s=1.0+0.4*+el.dataset.i; const b=ease((t-s)/0.6);
    el.style.opacity=b; el.style.transform=`translateX(${{(1-b)*140}}px)`;}});
  const c=document.querySelector('.clock'); const k=ease((t-3.2)/0.6); c.style.opacity=k;
  const left=Math.max(0,Math.round(T0-t)); document.getElementById('cd').textContent=pad(Math.floor(left/3600))+':'+pad(Math.floor(left%3600/60))+':'+pad(left%60);
  const hand=document.getElementById('hand'); if(hand) hand.style.transform=`rotate(${{t*360/2.5}}deg)`;
  const e=document.querySelector('.end'); const z=ease((t-{DUR - 2.8})/0.5);
  e.style.opacity=z; e.querySelector('.cta').style.transform=`scale(${{0.9+0.1*ease((t-{DUR - 2.3})/0.4)}})`;
  document.querySelector('.bar').style.width=(t/{DUR}*100)+'%';
}};
</script></body></html>"""


def make(variant, day, rows, out, ref=None, style="stadion"):
    from playwright.sync_api import sync_playwright
    ref = ref or datetime.now(NL)
    first_secs = max(0, int((rows[0][0] - ref).total_seconds()))
    tmp = ROOT / "social" / f".reelframes-{variant}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    page_file = tmp / "reel.html"
    page_file.write_text(html(variant, day, rows, first_secs), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto(page_file.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(300)
        for i in range(int(DUR * FPS)):
            pg.evaluate(f"frame({i / FPS})")
            pg.screenshot(path=str(tmp / f"f{i:04d}.jpg"), type="jpeg", quality=90)
        b.close()
    wav = music.write_wav(music.track(style, DUR), tmp / "music.wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "f%04d.jpg"), "-i", str(wav),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def auto(day):
    """Voor daily-post.yml: maakt elke dag social/posts/reel-<datum>.mp4 + .txt + .ts (20 min na de dagpost)."""
    rows = today_rows(day)
    if not rows:
        print("geen reel vandaag (niets met een tijd)")
        return None
    at = datetime.now(NL) + timedelta(minutes=20)  # elke dag, kort na de dagpost (wens Ronald 2-12)
    posts = ROOT / "social" / "posts"
    out = make("B", day, rows, posts / f"reel-{day}.mp4", at, style_for(day))
    out.with_suffix(".txt").write_text(caption(day, rows), encoding="utf-8")
    out.with_suffix(".ts").write_text(str(int(at.timestamp())))
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "auto":
        day = datetime.strptime(sys.argv[2], "%Y-%m-%d").date() if len(sys.argv) > 2 else datetime.now(NL).date()
        print(auto(day))
        sys.exit(0)
    variant = sys.argv[1] if len(sys.argv) > 1 else "A"
    day = datetime.strptime(sys.argv[2], "%Y-%m-%d").date() if len(sys.argv) > 2 else datetime.now(NL).date()
    style = sys.argv[3] if len(sys.argv) > 3 else "stadion"
    rows = today_rows(day)
    if not rows:
        sys.exit("geen wedstrijden met tijd op deze dag, geen reel")
    ref = datetime.combine(day, datetime.min.time(), NL).replace(hour=7, minute=5)
    print(make(variant, day, rows, ROOT / "social" / "reels" / f"reel-{variant}-{day}.mp4", ref, style))
