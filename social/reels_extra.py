"""Extra reel-soorten naast de dagreel (wens Ronald 2-12-2026, doel: bereik).

Soorten:
  wedstrijd  – één grote wedstrijd: teams, aftrap, zender, gratis/betaald, vaste aftraptijd (geen countdown: reels worden uren later nog bekeken)
  darts      – WK darts: de Nederlanders van vandaag + teller "nog X van 18 over"
  f1         – F1-weekend: alle sessies in Nederlandse tijd
  kijk       – "Zo kijk je ..." uitleg uit data/kijkgidsen.json (bewaar-reel)
  week       – maandag: de sportweek
  kaart      – gevechtsavond met veld fightcard (Glory/UFC): de volledige kaart (wens Ronald 11-12)
Alle soorten delen de huisstijl van ontwerp B (social/reel.py) en de eigen muziek (social/music.py).
Retentie: tekst staat vanaf frame 0 in beeld (geen leeg begin), snelle wissels, voortgangsbalk,
laatste beeld sluit aan op het eerste zodat de reel naadloos doorloopt.
"""
import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import music  # noqa: E402
import captions  # noqa: E402
from reel import DAYS, EMOJI, FONTS, FPS, LOGO, MONTHS, NL, ROOT, TV  # noqa: E402

DAG = ["ma", "di", "wo", "do", "vr", "za", "zo"]
FREE = {"nos": "Gratis bij de NOS", "viaplay": "Met Viaplay-abonnement", "kijk": "Via KIJK (betaald)",
        "hbo": "HBO Max met sport", "ziggo": "Ziggo Sport"}


def free_line(e):
    b, tv = e.get("broadcaster"), (e.get("tv_detail") or "")
    if b == "espn":
        return "ESPN 1: in het basispakket" if tv.startswith("ESPN 1") else "Met ESPN Compleet"
    if b == "ziggo" and "youtube" in tv.lower():
        return "Gratis op YouTube, geen abonnement nodig"
    if b == "ziggo" and e.get("sport") == "clubs":
        return "Gratis via Ziggo Sport Free"
    if b == "ziggo":
        return "Met Ziggo of Ziggo Sport Totaal"
    return FREE.get(b, "")


def load_events():
    ev = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))["events"]
    for e in ev:
        e["dt"] = datetime.fromisoformat(e["start"].replace("Z", "+00:00")).astimezone(NL) if e.get("start") else None
    return [e for e in ev if e["dt"]]


def dlabel(d):
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


# ---------------------------------------------------------------- HTML-bouwstenen
def page(body, dur, first_secs=None, extra_css=""):
    font = lambda f: (FONTS / f).as_uri()
    hand_logo = LOGO.replace('<line x1="32" y1="36" x2="32" y2="22"', '<line id=hand x1="32" y1="36" x2="32" y2="22"', 1)
    return f"""<!doctype html><html><head><meta charset=utf-8><style>
@font-face{{font-family:B;font-weight:800;src:url({font('barlow-condensed-latin-800-normal.woff2')})}}
@font-face{{font-family:B;font-weight:700;src:url({font('barlow-condensed-latin-700-normal.woff2')})}}
@font-face{{font-family:I;font-weight:400 500;src:url({font('inter-latin-400-normal.woff2')})}}
@font-face{{font-family:I;font-weight:600 700;src:url({font('inter-latin-700-normal.woff2')})}}
@font-face{{font-family:E;src:url({font('noto-emoji-sport.woff2')})}}
*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;font-family:I;overflow:hidden;position:relative;color:#fff;
 background:radial-gradient(1200px 900px at 50% 0%,#1F3354,#0F1A2B 70%)}}
.brand{{position:absolute;top:110px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:22px}}
.brand .lg{{width:110px;height:110px}} .lg svg{{width:100%;height:100%}}
.wm{{font:800 70px B}} .wm span{{color:#FF6A13}}
/* Raster op Instagram toont y 240-1680; rechtsboven (x>890, y 300-440) staat het afspeelicoon, linksonder (x<375, y 1510-1600) de teller */
.hook{{position:absolute;left:70px;right:70px;top:375px;text-align:center}}
.hook>.kick{{white-space:nowrap}}
.kick{{font:700 46px B;letter-spacing:7px;color:#FF6A13;text-transform:uppercase}}
.h1{{font:800 150px/.92 B;text-transform:uppercase;margin-top:14px}}
.sub{{font:500 46px I;color:#C9D1DD;margin-top:20px}}
.em{{font:normal 58px/1 E;color:#FF6A13;width:70px;text-align:center}}
.rows{{position:absolute;left:70px;right:70px;top:820px}}
.row{{display:flex;gap:24px;align-items:center;background:#ffffff10;border:2px solid #ffffff22;border-radius:28px;padding:24px 30px;margin-bottom:18px}}
.row b{{font:800 70px/1 B;color:#FF6A13;min-width:170px}} .row b small{{display:block;font:700 30px B;color:#C9D1DD;letter-spacing:2px}}
.n{{display:block;font:700 40px/1.15 I}} .z{{display:block;font:500 30px I;margin-top:6px;opacity:.75}}
.pill{{display:inline-block;border:4px solid #FF6A13;border-radius:999px;padding:16px 44px;font:800 60px B;white-space:nowrap}}
.cd{{font:800 96px/1 B;letter-spacing:2px;font-variant-numeric:tabular-nums}}
.end{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;background:#0F1A2B;opacity:0}}
.end .lg{{width:240px;height:240px}} .end .wm{{font-size:116px;margin-top:36px}}
.end p{{font:500 46px/1.4 I;margin-top:30px;color:#C9D1DD}}
.end .cta{{margin-top:56px;background:#FF6A13;color:#0F1A2B;font:800 66px B;padding:24px 64px;border-radius:999px;text-transform:uppercase}}
.bar{{position:absolute;left:0;bottom:0;height:14px;background:#FF6A13}}
#hand{{transform-origin:32px 36px}}
[data-in]{{opacity:0}}
{extra_css}
</style></head><body>
<div class=brand><div class=lg>{hand_logo}</div><div class=wm>hoelaatbegint<span>.nl</span></div></div>
{body}
<div class=bar></div>
<script>
const ease=x=>1-Math.pow(1-Math.min(Math.max(x,0),1),3);
const pad=n=>String(n).padStart(2,'0'); const T0={first_secs if first_secs is not None else 'null'};
function fit(){{
  // bovenregel naast het afspeelicoon houden (max 680 breed) en quote passend maken
  document.querySelectorAll('.hook>.kick').forEach(k=>{{const r=document.createRange(); r.selectNodeContents(k); let s=46;
    k.style.fontSize=''; k.style.letterSpacing=''; while(r.getBoundingClientRect().width>680&&s>30){{s-=1; k.style.fontSize=s+'px'; k.style.letterSpacing=(s/46*5)+'px';}}}});
  document.querySelectorAll('[data-fit]').forEach(q=>{{let s=+q.dataset.size; q.style.fontSize=s+'px';
    while(q.offsetHeight>+q.dataset.fit&&s>40){{s-=1; q.style.fontSize=s+'px';}}}});
}}
document.fonts.ready.then(fit);
window.frame=function(t){{
  // hook staat vanaf frame 0 in beeld (geen leeg begin), schaalt licht in
  const h=document.querySelector('.hook'); if(h){{h.style.transform=`scale(${{1.06-0.06*ease(t/0.6)}})`;}}
  // Instagram/TikTok nemen frame 0 als omslag (grid): alles van het eerste beeld staat er meteen (13-12, kaart-reel had maar 1 regel).
  // Alleen wat na een wissel (data-out) komt, schuift nog in.
  const outs=[...document.querySelectorAll('[data-out]')].map(x=>+x.dataset.out); const FIRST_OUT=outs.length?Math.min(...outs):Infinity;
  document.querySelectorAll('[data-in]').forEach(el=>{{const s=+el.dataset.in; const b=s<FIRST_OUT?1:ease((t-s)/0.5);
    const o=el.dataset.out?1-ease((t-(+el.dataset.out))/0.35):1;
    el.style.opacity=b*o; el.style.transform=`translateX(${{(1-b)*140-(1-o)*140}}px)`;}});
  const cd=document.getElementById('cd'); if(cd&&T0!==null){{const l=Math.max(0,Math.round(T0-t));
    cd.textContent=(l>=86400?Math.floor(l/86400)+'d ':'')+pad(Math.floor(l%86400/3600))+':'+pad(Math.floor(l%3600/60))+':'+pad(l%60);}}
  const hd=document.getElementById('hand'); if(hd) hd.style.transform=`rotate(${{t*360/2.5}}deg)`;
  const e=document.querySelector('.end'); const z=ease((t-{dur - 2.6})/0.45);
  // laatste 0,35 s terug naar het beginbeeld: naadloze loop
  const back=ease((t-{dur - 0.35})/0.35); e.style.opacity=z*(1-back);
  e.querySelector('.cta').style.transform=`scale(${{0.9+0.1*ease((t-{dur - 2.2})/0.4)}})`;
  document.querySelector('.bar').style.width=(t/{dur}*100)+'%';
}};
</script></body></html>"""


def endcard(text, cta="Link in bio"):
    return (f"<div class=end><div class=lg>{LOGO}</div><div class=wm>hoelaatbegint<span>.nl</span></div>"
            f"<p>{text}</p><div class=cta>{escape(cta)}</div></div>")


def render(html, dur, out, style, first_secs=None):
    from playwright.sync_api import sync_playwright
    tmp = ROOT / "social" / f".reelframes-{out.stem}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    f = tmp / "reel.html"
    f.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto(f.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(300)
        for i in range(int(dur * FPS)):
            pg.evaluate(f"frame({i / FPS})")
            pg.screenshot(path=str(tmp / f"f{i:04d}.jpg"), type="jpeg", quality=90)
        b.close()
    wav = music.write_wav(music.track(style, dur), tmp / "m.wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "f%04d.jpg"), "-i", str(wav),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def tags(*t):
    return " ".join(dict.fromkeys(x for x in " ".join(t).split() if x))


# ---------------------------------------------------------------- soorten
def wedstrijd(e, ref, out):
    """Eén grote wedstrijd."""
    dur = 11.0
    home, _, away = e["title"].replace(" (vrouwen)", "").partition(" – ")
    label = {"leeuwinnen": "Leeuwinnen", "voetbal": "Oranje"}.get(e["sport"]) or (e.get("round") or "")
    when = "Vanavond" if e["dt"].hour >= 17 and e["dt"].date() == ref.date() else ("Vandaag" if e["dt"].date() == ref.date() else
            "Vannacht" if e["dt"].hour < 6 and e["dt"].date() == ref.date() + timedelta(days=1) else DAYS[e["dt"].weekday()].capitalize())
    tv = e.get("tv_detail") or TV.get(e.get("broadcaster"), "")
    fl = free_line(e)
    body = f"""<div class=hook><div class=kick>{escape(when)} · {escape(label)}</div>
<div class=h1 style="font-size:{130 if len(home) > 12 else 160}px">{escape(home)}</div><div class=sub style="font:800 70px B;color:#FF6A13">tegen</div>
<div class=h1 style="font-size:{130 if len(away) > 12 else 160}px">{escape(away)}</div></div>
<div class=rows style="top:1040px;text-align:center">
<div data-in=0.6><span class=pill style="font-size:120px;border:none;background:#FF6A13;color:#0F1A2B">{e['dt']:%H:%M}</span></div>
<div data-in=1.1 style="margin-top:46px;font:700 54px I">{EMOJI.get(e['sport'], '')and f"<span style='font-family:E;color:#FF6A13'>{EMOJI.get(e['sport'])}</span> "}{escape(tv)}</div>
{f'<div data-in=1.5 style="margin-top:20px;font:500 42px I;color:#C9D1DD">{escape(fl)}</div>' if fl else ''}</div>
{endcard('Countdown en agenda-knop<br>voor elke wedstrijd')}"""
    secs = int((e["dt"] - ref).total_seconds())
    music_style = "oranje" if e["sport"] in ("voetbal", "leeuwinnen") else ("dancepop" if e["sport"] in ("clubs", "handbal") else "house" if e["sport"] in ("boksen", "glory", "ufc") else "nacht")
    render(page(body, dur, secs), dur, out, music_style, secs)
    cap = (f"{captions.emoji(e)} {when.upper()}: {e['title']} ⏱️\n\n"
           f"🕒 {'Aftrap' if e['sport'] in ('clubs', 'voetbal', 'leeuwinnen') else 'Opkomst' if e['sport'] == 'boksen' else 'Begin'} {e['dt']:%H:%M} (Nederlandse tijd)\n📺 {tv}" + (f"\n💸 {fl}" if fl else "") +
           (f"\n\n🗣️ De kijk van Ronald (maker van hoelaatbegint.nl):\n{e['take']}\n\nBen jij het met hem eens? Zeg het in de comments 👇\n\n"
              if e.get("take") else "\n\nWie wint er? Zeg het in de comments 👇\nTag iemand met wie je kijkt.\n\n")
           + tags(*([] if e["sport"] in ("voetbal", "leeuwinnen", "handbal") else ["#" + home.replace(" ", "").replace("FC", "").lower(), "#" + away.replace(" ", "").replace("FC", "").lower()]),
                  captions.tagline([e])))
    return out, cap


def darts(day, rows, left, out, total=18):
    """WK darts: Nederlanders van vandaag. rows = [(tijd|None, speler, tegenstander)]."""
    dur = 12.0
    # Tijd = begin van de sessie; een partij kan later beginnen (Ronald 12-12): daarom 'vanaf'
    items = "".join(f"<div class=row data-in={0.5 + 0.35 * i:.2f}><b><small>{'VANAF' if t else ''}</small>{escape(t or '––:––')}</b><div><span class=n>{escape(p)}</span>"
                    f"<span class=z>tegen {escape(o)}</span></div></div>" for i, (t, p, o) in enumerate(rows[:6]))
    pct = int((left or 0) / total * 100)
    body = f"""<div class=hook><div class=kick>WK darts · {DAYS[day.weekday()][:2]} {day.day} {MONTHS[day.month - 1][:3]}</div><div class=h1>Hoe laat<br>gooien ze?</div></div>
<div class=rows style="top:760px">{items}
{f"""<div data-in=2.8 style="margin-top:34px;background:#FF6A13;color:#0F1A2B;border-radius:28px;padding:26px 34px">
<div style="font:800 64px B">NOG {left} VAN DE {total}</div><div style="font:600 34px I">Nederlanders in het toernooi</div>
<div style="height:18px;background:#0F1A2B33;border-radius:9px;margin-top:16px"><div style="height:18px;width:{pct}%;background:#0F1A2B;border-radius:9px"></div></div></div>""" if left is not None else ""}</div>
{endcard('Elke Nederlander: tijd,<br>tegenstander en uitslag')}"""
    render(page(body, dur), dur, out, "darts" if day.month in (12, 1) else "spanning")
    cap = (f"🎯 WK darts vandaag: zo laat gooien de Nederlanders ({dlabel(day)})\n\n" +
           "\n".join(f"🎯 {'vanaf ' + t if t else 'tijd volgt'} · {p} – {o}" for t, p, o in rows) +
           "\n\n(De tijd is het begin van de sessie; een partij kan later beginnen.)\n\n" +
           (f"Nog {left} van de {total} Nederlanders in de race. " if left is not None else "") + "Wie wordt wereldkampioen? 👇\n\n"
           "📺 Live bij Viaplay · alle tijden en uitslagen: link in bio\n\n#wkdarts #darts #pdc #vangerwen #vanveen #ally pally #hoelaatbegint").replace("#ally pally", "#allypally")
    return out, cap


def darts_ko(day, ronde, rows, out):
    """WK darts zonder Nederlanders (kwartfinale/halve finale/finale, wens Ronald 1-1-2027).
    rows = [(tijd 'HH:MM', speler A, speler B, uitleg)]; tijd = begin van de sessie ('VANAF')."""
    dur = 12.0
    sur = lambda n: n.split()[-1]
    items = "".join(f"<div class=row data-in={0.5 + 0.35 * i:.2f}><b><small>VANAF</small>{escape(t)}</b><div><span class=n>{escape(sur(a))} – {escape(sur(b))}</span>"
                    f"<span class=z>{escape(z)}</span></div></div>" for i, (t, a, b, z) in enumerate(rows[:6]))
    kop = {"Kwartfinale": "kwartfinales", "Halve finale": "halve finales", "Finale": "finale"}.get(ronde, ronde.lower())
    body = f"""<div class=hook><div class=kick>WK darts · {escape(kop)} · {DAYS[day.weekday()][:2]} {day.day} {MONTHS[day.month - 1][:3]}</div><div class=h1>Hoe laat<br>gooien ze?</div></div>
<div class=rows style="top:760px">{items}</div>
{endcard('Alle tijden en uitslagen<br>van het WK darts')}"""
    render(page(body, dur), dur, out, "darts")
    cap = (f"🎯 WK darts: hoe laat {'is' if ronde == 'Finale' else 'zijn'} de {kop}? ({dlabel(day)})\n\n" +
           "\n".join(f"🎯 vanaf {t} · {a} – {b}" for t, a, b, z in rows) +
           "\n\n(De tijd is het begin van de sessie; de tweede partij begint na afloop van de eerste.)\n\n"
           + ("Wie wordt wereldkampioen? 👇" if ronde == "Finale" else "Wie gaat er door? 👇") +
           "\n\n📺 Live bij Viaplay · alle tijden: link in bio\n\n#wkdarts #darts #pdc #allypally #hoelaatbegint")
    return out, cap


def f1(events, gp, out, ref):
    dur = 11.0
    items = "".join(f"<div class=row data-in={0.5 + 0.35 * i:.2f}><b><small>{DAG[e['dt'].weekday()].upper()} {e['dt'].day}</small>{e['dt']:%H:%M}</b>"
                    f"<div><span class=n>{escape((e['title'].split(': ')[-1] if ': ' in e['title'] else 'Race').capitalize())}</span>"
                    f"<span class=z>{escape(e.get('tv_detail') or TV.get(e.get('broadcaster'), ''))}</span></div></div>" for i, e in enumerate(events))
    race = events[-1]
    secs = int((race["dt"] - ref).total_seconds())
    body = f"""<div class=hook><div class=kick>Formule 1 · Nederlandse tijd</div><div class=h1 style="font-size:{120 if len(gp) > 16 else 140}px">{escape(gp)}</div></div>
<div class=rows style="top:800px">{items}</div>
{endcard('Alle F1-tijden en<br>de kalender 2027')}"""
    render(page(body, dur, secs), dur, out, "vice", secs)
    cap = (f"🏎️ {gp}: alle tijden in Nederlandse tijd\n\n" +
           "\n".join(f"🏎️ {DAG[e['dt'].weekday()]} {e['dt']:%H:%M} · {(e['title'].split(': ')[-1] if ': ' in e['title'] else 'Race').capitalize()}" for e in events) +
           "\n\n📺 Live bij Viaplay\nBewaar deze, dan mis je de start niet 📌\n\n#formule1 #f1 #verstappen #abudhabigp #hoelaatbegint")
    return out, cap


def kijk(slug, out):
    g = json.loads((ROOT / "data" / "kijkgidsen.json").read_text(encoding="utf-8"))[slug]
    dur = 13.0
    lbl = {"Betaald": "#FF6A13", "Deels gratis": "#3DDC97", "Gratis": "#3DDC97", "Nog niet": "#9FB0C6"}
    items = "".join(f"<div class=row data-in={0.7 + 0.6 * i:.2f} style='display:block'><div style='display:flex;justify-content:space-between;align-items:center'>"
                    f"<span class=n style='font-size:46px'>{escape(n)}</span><span style='font:800 40px B;color:{lbl.get(l, '#FF6A13')};text-transform:uppercase'>{escape(l)}</span></div>"
                    f"<span class=z style='font-size:32px;line-height:1.35'>{escape(d)}</span></div>" for i, (n, d, l) in enumerate(g["options"][:3]))
    title = g["h1"].split(":")[0]
    body = f"""<div class=hook><div class=kick>Bewaar deze 📌</div><div class=h1 style="font-size:132px">{escape(title)}</div><div class=sub>Zo kijk je het in Nederland</div></div>
<div class=rows style="top:820px">{items}</div>
{endcard('Waar kijk je welke sport?<br>Alles op één plek')}"""
    render(page(body, dur, extra_css=".hook .kick{font-family:I;letter-spacing:2px}"), dur, out, "chill")
    cap = (f"📺 {g['h1']}\n\n" + "\n".join(f"• {n}: {l.lower()}" for n, d, l in g["options"][:3]) +
           "\n\nBewaar deze reel 📌 en stuur hem naar wie altijd vraagt waar het op is.\nVolledige uitleg: link in bio\n\n"
           + tags({"darts": "#wkdarts #darts #viaplay", "f1": "#formule1 #f1 #viaplay", "clubs": "#championsleague #ziggosport"}.get(g["sport"], ""), "#sportoptv #hoelaatbegint"))
    return out, cap


def _bout(a, b, l):
    """(naam, onderschrift) voor een gevecht; 'Winnaar ... – Winnaar ...' wordt de ronde zelf."""
    if a.startswith("Winnaar"):
        main, _, rest = l.partition(", ")
        if rest:
            return main, rest[:1].upper() + rest[1:]
        x, y = a.replace("Winnaar ", ""), b.replace("Winnaar ", "")
        return main, f"Winnaars {x} en {y.split()[-1]}"
    return f"{a} – {b}", l


def kaart(e, out):
    """Gevechtsavond: de volledige kaart. Eerst de main card, dan de voorrondes."""
    dur = 14.0
    name = e["title"].split(":")[0]
    short = name.replace("Glory ", "").replace("UFC ", "UFC ") if len(name) > 12 else name
    when = DAYS[e["dt"].weekday()].capitalize()
    blocks = e["fightcard"]
    css = (".fc{position:absolute;left:70px;right:70px;top:700px}.fc .hd{font:800 50px B;color:#FF6A13;text-transform:uppercase;letter-spacing:3px;margin-bottom:14px}"
           ".fc .hd small{font:600 32px I;color:#C9D1DD;letter-spacing:0;text-transform:none;margin-left:10px}"
           ".fr{border-bottom:2px solid #ffffff22;padding:15px 0}.fr .n{font-size:40px}.fr .z{font-size:28px;margin-top:4px}"
           ".fr.top .n{font-size:46px;color:#fff}.fr.top{border:3px solid #FF6A13;border-radius:24px;padding:16px 24px;margin-bottom:6px}")
    phases, t0 = [], 0.45
    span = (dur - 2.8 - t0) / len(blocks)
    for bi, blk in enumerate(blocks):
        start, end = t0 + bi * span, t0 + (bi + 1) * span - 0.2
        last = bi == len(blocks) - 1
        tvs = re.sub(r" \([^)]*\)", "", blk["tv"])
        rows = "".join(
            f"<div class='fr{' top' if bi == 0 and i == 0 else ''}' data-in={-1 if bi == 0 and i == 0 else start + 0.25 + 0.22 * i:.2f}{'' if last else f' data-out={end:.2f}'}>"
            f"<span class=n>{escape(n)}</span>{f'<span class=z>{escape(z)}</span>' if z else ''}</div>"
            for i, (n, z) in enumerate(_bout(*x) for x in blk["bouts"]))
        phases.append(f"<div class=fc><div class=hd data-in={-1 if bi == 0 else start:.2f}{'' if last else f' data-out={end:.2f}'}>{escape(blk['name'].split(' (')[0])}"
                      f"<small>vanaf {escape(blk['time'])} · {escape(tvs)}</small></div>{rows}</div>")
    body = (f"<div class=hook style='top:270px'><div class=kick>{escape(when)} · {escape(e.get('venue') or e.get('city') or '')}</div>"
            f"<div class=h1 style='font-size:{120 if len(short) > 10 else 140}px'>{escape(short)}</div><div class=sub>De volledige kaart</div></div>"
            + "".join(phases) + endcard("Alle tijden en de<br>volledige kaart"))
    render(page(body, dur, extra_css=css), dur, out, "house")
    lines = [f"🥊 {name}: de volledige kaart ({when.lower()} {e['dt'].day} {MONTHS[e['dt'].month - 1]}, {e.get('venue') or e.get('city')})", ""]
    for blk in blocks:
        lines.append(f"🕒 {blk['name']}, vanaf {blk['time']} · {blk['tv']}")
        lines += [f"🥊 {n}" + (f" · {z[:1].lower() + z[1:]}" if z else "") for n, z in (_bout(*x) for x in blk["bouts"])]
        lines.append("")
    lines += ["Op welk gevecht verheug jij je het meest? 👇", "Bewaar deze, dan weet je wie er wanneer vecht 📌", "",
              tags(captions.tagline([e]), "#hoelaatbegint")]
    return out, "\n".join(lines)


PRIO = {"voetbal": 0, "leeuwinnen": 0, "f1": 1, "handbal": 1, "darts": 2, "glory": 2, "boksen": 2, "ufc": 3, "schaatsen": 3, "clubs": 4}
BIGCLUB = ("Ajax", "Feyenoord", "PSV", "AZ", "Twente")


def highlights(evs, n=6):
    """Topmomenten van de week: eerst één per dag (belangrijkste), dan aanvullen. Op tijd gesorteerd."""
    w = lambda e: (PRIO.get(e["sport"], 5) - (1 if any(c in e["title"] for c in BIGCLUB) else 0), e["dt"])
    picked, days = [], set()
    for e in sorted(evs, key=w):
        if e["dt"].date() not in days:
            picked.append(e); days.add(e["dt"].date())
    for e in sorted(evs, key=w):
        if len(picked) >= n:
            break
        if e not in picked:
            picked.append(e)
    return sorted(picked[:n], key=lambda e: e["dt"])


def week(monday, evs, out):
    evs = highlights([e for e in evs if "loting" not in e["title"].lower()])
    dur = 12.0
    sun = monday + timedelta(days=6)
    items = "".join(f"<div class=row data-in={0.5 + 0.3 * i:.2f}><i class=em>{EMOJI.get(e['sport'], '')}</i><b><small>{DAG[e['dt'].weekday()].upper()}{' VANAF' if e['sport'] == 'darts' else ''}</small>{e['dt']:%H:%M}</b>"
                    f"<div><span class=n>{escape(e['title'])}</span><span class=z>{escape(e.get('tv_detail') or TV.get(e.get('broadcaster'), ''))}</span></div></div>"
                    for i, e in enumerate(evs[:6]))
    body = f"""<div class=hook><div class=kick>{monday.day} t/m {sun.day} {MONTHS[sun.month - 1]}</div><div class=h1>De sportweek</div></div>
<div class=rows style="top:700px">{items}</div>
{endcard('De hele week, met zender<br>en countdown')}"""
    render(page(body, dur, extra_css=".row{padding:18px 26px;margin-bottom:14px}.row b{font-size:62px;min-width:150px}.n{font-size:36px}"), dur, out, "nacht")
    cap = ("📅 De sportweek met Nederlanders (" + f"{monday.day}–{sun.day} {MONTHS[sun.month - 1]})\n\n" +
           "\n".join(f"{captions.emoji(e)} {DAG[e['dt'].weekday()]} {'vanaf ' if e['sport'] == 'darts' else ''}{e['dt']:%H:%M} · {e['title']}" for e in evs[:10]) +
           "\n\nWaar kijk jij het meest naar uit? 👇\nBewaar deze voor de hele week 📌\n\n" + captions.tagline(evs, "#sportweek #sportoptv #hoelaatbegint"))
    return out, cap


# ---------------------------------------------------------------- voorbeelden
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "auto":
    import importlib  # noqa
    _day = datetime.strptime(sys.argv[2], "%Y-%m-%d").date() if len(sys.argv) > 2 else datetime.now(NL).date()
    sys.argv = [sys.argv[0], "__auto__", str(_day)]
if __name__ == "__main__" and sys.argv[1:2] != ["__auto__"]:
    out = ROOT / "social" / "reels"
    ev = load_events()
    ref = datetime(2026, 12, 5, 9, 0, tzinfo=NL)
    sel = sys.argv[1:] or ["wedstrijd", "darts", "f1", "kijk", "week", "kaart"]
    caps = {}
    if "wedstrijd" in sel:
        e = next(x for x in ev if "Slovenië" in x["title"] and x["dt"].date() == date(2026, 12, 5))
        caps["wedstrijd"] = wedstrijd(e, ref.replace(hour=12), out / "voorbeeld-wedstrijd.mp4")
    if "darts" in sel:
        caps["darts"] = darts(date(2026, 12, 11), [("13:30", "Kevin Doets", "Dawid Herberg"), ("20:00", "Gian van Veen", "Fred Krueger"),
                                                    ("21:15", "Christian Kist", "Luke Littler")], 18, out / "voorbeeld-darts.mp4")
    if "f1" in sel:
        caps["f1"] = f1([x for x in ev if x["sport"] == "f1" and "Abu Dhabi" in x["title"]], "GP van Abu Dhabi", out / "voorbeeld-f1.mp4",
                        datetime(2026, 12, 4, 9, 0, tzinfo=NL))
    if "kijk" in sel:
        caps["kijk"] = kijk("darts-kijken", out / "voorbeeld-kijk.mp4")
    if "week" in sel:
        m = date(2026, 11, 30)
        wk = sorted([x for x in ev if m <= x["dt"].date() <= m + timedelta(days=6) and x.get("nl", True)], key=lambda x: x["dt"])
        caps["week"] = week(m, wk, out / "voorbeeld-week.mp4")
    if "kaart" in sel:
        caps["kaart"] = kaart(next(x for x in ev if x.get("fightcard")), out / "voorbeeld-kaart.mp4")
    for k, (o, c) in caps.items():
        o.with_suffix(".txt").write_text(c, encoding="utf-8")
        print(o)


# ---------------------------------------------------------------- automatisch (daily-post.yml)
TOP = ("Ajax", "Feyenoord", "PSV", "AZ", "FC Twente")


def big_match(evs, day):
    """De grootste wedstrijd van de dag, of None: Oranje/Leeuwinnen/handbal-Oranje, Champions League met NL-club, topduel."""
    cand = []
    for e in evs:
        if e["dt"].date() != day or not e.get("nl", True):
            continue
        rnd = (e.get("round") or "").lower()
        score = None
        if e["sport"] in ("voetbal", "leeuwinnen"):
            score = 0
        elif e["sport"] == "handbal" and "Nederland" in e["title"]:
            score = 1
        elif e["sport"] == "clubs" and ("champions" in rnd or "champions" in (e.get("tournament") or "")):
            score = 1
        elif e["sport"] == "clubs" and sum(c in e["title"] for c in TOP) >= 2:
            score = 2
        if score is not None and "loting" not in e["title"].lower():
            cand.append((score, e["dt"], e))
    return min(cand, key=lambda x: (x[0], x[1]))[2] if cand else None


def plan(day, now):
    """Geeft [(soort, maker)] voor vandaag, max 2, op prioriteit."""
    evs = load_events()
    out = ROOT / "social" / "posts"
    todo = []
    m = big_match(evs, day)
    if m and not m.get("take"):  # heeft Ronald een mening over deze wedstrijd, dan alleen zijn kijk-reel (akkoord 20-12)
        todo.append(("wedstrijd", lambda: wedstrijd(m, now, out / f"reel-wedstrijd-{day}.mp4"), m["dt"] - timedelta(hours=4)))
    for fe in [e for e in evs if e.get("fightcard") and e["dt"].date() == day][:1]:
        todo.append(("kaart", lambda fe=fe: kaart(fe, out / f"reel-kaart-{fe['id']}.mp4"),
                     min(datetime.combine(day, datetime.min.time(), NL).replace(hour=13), fe["dt"] - timedelta(hours=4))))
    wk = [e for e in evs if e.get("tournament") == "wk-darts" and e["dt"].date() == day and e.get("participants")]
    if wk:
        t = json.loads((ROOT / "data" / "tournaments.json").read_text(encoding="utf-8"))["wk-darts"]
        nl = [p for p, _ in t["players"]]
        done = [e for e in evs if e.get("tournament") == "wk-darts" and e.get("winner")]
        out_players = {p for e in done for p in e.get("participants", []) if e.get("winner") != p and p in nl}  # alleen Nederlanders tellen
        # Ontbreekt een uitslag van een eerdere dag met een Nederlander, dan geen teller (liever niets dan een verkeerd getal; Ronald 12-12)
        pending = [e for e in evs if e.get("tournament") == "wk-darts" and e["dt"].date() < day and not e.get("winner")
                   and any(p in nl for p in e.get("participants", []))]
        rows = [(f"{e['dt']:%H:%M}", e["participants"][0], next((x.strip() for x in e["title"].split("–") if x.strip() != e["participants"][0]), ""))
                for e in sorted(wk, key=lambda e: e["dt"])]
        todo.append(("darts", lambda: darts(day, rows, None if pending else len(nl) - len(out_players), out / f"reel-darts-{day}.mp4", len(nl)),
                     datetime.combine(day, datetime.min.time(), NL).replace(hour=10)))
    if not wk:  # WK darts zonder Nederlanders: kwartfinale, halve finale, finale met het programma (veld bouts, Ronald 1-1-2027)
        for ko in [e for e in evs if e.get("tournament") == "wk-darts" and e["dt"].date() == day and e.get("bouts")][:1]:
            rows = [(f"{datetime.fromisoformat(b['start'].replace('Z', '+00:00')).astimezone(NL):%H:%M}", b["a"], b["b"], b.get("note", ""))
                    for b in ko["bouts"]]
            todo.append(("darts", lambda ko=ko, rows=rows: darts_ko(day, ko.get("round", ""), rows, out / f"reel-darts-{day}.mp4"),
                         datetime.combine(day, datetime.min.time(), NL).replace(hour=10)))
    if day.weekday() == 4:  # vrijdag: F1-weekend
        f1e = sorted([e for e in evs if e["sport"] == "f1" and day <= e["dt"].date() <= day + timedelta(days=2)], key=lambda e: e["dt"])
        if f1e:
            gp = f1e[-1]["title"].split(":")[0]
            todo.append(("f1", lambda: f1(f1e, gp, out / f"reel-f1-{day}.mp4", now), datetime.combine(day, datetime.min.time(), NL).replace(hour=10)))
    gidsen = json.loads((ROOT / "data" / "kijkgidsen.json").read_text(encoding="utf-8"))
    for slug, g in gidsen.items():
        if slug.startswith("_"):
            continue
        sp = g.get("filter", {}).get("sport", [])
        match = (lambda e: e.get("tournament") == "wk-darts") if slug == "darts-kijken" else (lambda e: e["sport"] in sp)
        future = sorted(e["dt"].date() for e in evs if match(e) and e["dt"].date() >= day)
        past = [e for e in evs if match(e) and day - timedelta(days=45) <= e["dt"].date() < day]
        if future and (future[0] - day).days == 2 and not past:  # 2 dagen voor de start (WK darts) of herstart na 45 dagen pauze
            todo.append(("kijk", lambda s=slug: kijk(s, out / f"reel-kijk-{s}-{day}.mp4"), datetime.combine(day, datetime.min.time(), NL).replace(hour=19)))
    if day.weekday() == 0:
        wkevs = sorted([e for e in evs if day <= e["dt"].date() <= day + timedelta(days=6) and e.get("nl", True)], key=lambda e: e["dt"])
        if wkevs:
            todo.append(("week", lambda: week(day, wkevs, out / f"reel-week-{day}.mp4"), datetime.combine(day, datetime.min.time(), NL).replace(hour=9)))
    return todo[:2]


def auto(day):
    now = datetime.now(NL)
    made = []
    for kind, maker, at in plan(day, now):
        at = max(at, now + timedelta(minutes=45))  # niet tegelijk met de dagpost en de dagreel
        o, cap = maker()
        o.with_suffix(".txt").write_text(cap, encoding="utf-8")
        o.with_suffix(".ts").write_text(str(int(at.timestamp())))
        made.append((kind, o.name, f"{at:%H:%M}"))
    print(made or "geen extra reels vandaag")


if __name__ == "__main__" and sys.argv[1:2] == ["__auto__"]:
    auto(datetime.strptime(sys.argv[2], "%Y-%m-%d").date())
