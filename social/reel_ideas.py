"""Voorbeelden van 6 ideeën voor de dagreel (vervanging van de countdown). Alleen om te bekijken, niet live.

python social/reel_ideas.py [YYYY-MM-DD] -> social/reels/ideeen-<datum>.mp4 (6 x 6 s, met titelbalk per idee)
"""
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import music  # noqa: E402
import reel  # noqa: E402

ROOT = reel.ROOT
FPS, SEG = 30, 6.0
# Geschatte duur incl. rust/pauzes, alleen voor 'klaar om' en de tijdlijn
DURATION = {"clubs": 115, "voetbal": 115, "leeuwinnen": 115, "handbal": 95, "hockey": 100, "f1": 120,
            "darts": 180, "schaatsen": 150, "veldrijden": 75, "glory": 180, "ufc": 240, "boksen": 240}
BIGCLUB = ("Ajax", "Feyenoord", "PSV", "AZ", "FC Twente", "Nederland")
ARROW = "<svg width=34 height=34 viewBox='0 0 24 24' style='vertical-align:-4px'><path d='M4 12h14M13 6l6 6-6 6' stroke='#FF6A13' stroke-width='3' fill='none' stroke-linecap='round'/></svg>"


def data(day):
    rows = reel.today_rows(day)
    evs = [e for _, e in sorted(reel.EVENTS_OF_DAY.get(day, []), key=lambda x: x[0])]
    out = []
    for (dt, em, t, z), e in zip(rows, evs):
        end = dt + timedelta(minutes=DURATION.get(e["sport"], 120))
        out.append({"dt": dt, "end": end, "em": em, "t": t, "z": z, "sport": e["sport"]})
    return out


def shell(day, idea, title, body, js, css=""):
    font = lambda f: (reel.FONTS / f).as_uri()
    label = f"{reel.DAYS[day.weekday()]} {day.day} {reel.MONTHS[day.month - 1]}"
    return f"""<!doctype html><html><head><meta charset=utf-8><style>
@font-face{{font-family:B;font-weight:800;src:url({font('barlow-condensed-latin-800-normal.woff2')})}}
@font-face{{font-family:B;font-weight:700;src:url({font('barlow-condensed-latin-700-normal.woff2')})}}
@font-face{{font-family:I;font-weight:400 500;src:url({font('inter-latin-400-normal.woff2')})}}
@font-face{{font-family:I;font-weight:600 700;src:url({font('inter-latin-700-normal.woff2')})}}
@font-face{{font-family:E;src:url({font('noto-emoji-sport.woff2')})}}
*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:I;color:#fff;background:radial-gradient(1200px 900px at 50% 0%,#1F3354,#0F1A2B 70%)}}
.idea{{position:absolute;top:0;left:0;right:0;background:#FFD23F;color:#0F1A2B;font:800 44px B;letter-spacing:3px;text-align:center;padding:18px;text-transform:uppercase;z-index:9}}
.brand{{position:absolute;top:150px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:20px}}
.brand .logo{{width:96px;height:96px}} .logo svg{{width:100%;height:100%}}
.wm{{font:800 64px B}} .wm span{{color:#FF6A13}}
.head{{position:absolute;top:290px;left:0;right:0;text-align:center}}
h1{{font:800 116px/.95 B;text-transform:uppercase}} .date{{font:500 42px I;color:#C9D1DD;margin-top:12px}}
.em{{font:normal 54px/1 E;color:#FF6A13;width:64px;text-align:center}}
.row{{display:flex;gap:24px;align-items:center;border-radius:28px;padding:24px 30px;margin-bottom:20px;background:#ffffff10;border:2px solid #ffffff22}}
.row b{{font:800 72px/1 B;color:#FF6A13;min-width:170px}}
.n{{display:block;font:700 40px/1.15 I}} .z{{display:block;font:500 30px I;margin-top:6px;opacity:.75}}
.list{{position:absolute;left:70px;right:70px;top:640px}}
.bar{{position:absolute;left:0;bottom:0;height:14px;background:#FF6A13}}
{css}</style></head><body>
<div class=idea>Idee {idea} · {escape(title)}</div>
<div class=brand><div class=logo>{reel.LOGO}</div><div class=wm>hoelaatbegint<span>.nl</span></div></div>
<div class=head><h1>Vandaag op tv</h1><div class=date>{label}</div></div>
{body}<div class=bar></div>
<script>
const ease=x=>1-Math.pow(1-Math.min(Math.max(x,0),1),3);
const slide=(sel,start,gap)=>document.querySelectorAll(sel).forEach((el,i)=>{{const b=ease((T-start-gap*i)/0.5);el.style.opacity=b;el.style.transform=`translateX(${{(1-b)*140}}px)`;}});
let T=0;
window.frame=function(t){{T=t;
  const h=document.querySelector('.head');const a=ease(t/0.6);h.style.opacity=a;h.style.transform=`translateY(${{(1-a)*50}}px)`;
  document.querySelector('.bar').style.width=(t/{SEG}*100)+'%';
  {js}
}};
</script></body></html>"""


def rows_html(items, extra=lambda r: ""):
    return "".join(f"<div class=row><i class=em>{r['em']}</i><b>{r['dt']:%H:%M}</b><div><span class=n>{escape(r['t'])}</span>"
                   f"<span class=z>{escape(r['z'])}</span>{extra(r)}</div></div>" for r in items)


def idea1(day, d):  # flip-klok
    hhmm = f"{d[0]['dt']:%H%M}"
    cards = "".join(f"<div class=flip id=f{i}><span>0</span></div>" + ("<div class=colon>:</div>" if i == 1 else "") for i in range(4))
    body = f"""<div style="position:absolute;top:700px;left:0;right:0;text-align:center">
<div style="font:700 44px B;letter-spacing:8px;color:#FF6A13">EERSTE AFTRAP VANDAAG</div>
<div style="display:flex;justify-content:center;gap:18px;margin-top:40px">{cards}</div>
<div class=sub style="margin-top:56px;font:700 46px I">{d[0]['em'] and f"<span style='font-family:E;color:#FF6A13'>{d[0]['em']}</span> "}{escape(d[0]['t'])}</div>
<div class=sub style="margin-top:12px;font:500 38px I;color:#C9D1DD">{escape(d[0]['z'])}</div>
<div class=sub style="margin-top:70px;font:600 38px I;color:#C9D1DD">+ nog {len(d) - 1} {'wedstrijd' if len(d) == 2 else 'wedstrijden'} vanavond</div></div>"""
    css = """.flip{width:180px;height:250px;background:#16243A;border-radius:22px;display:flex;align-items:center;justify-content:center;
font:800 220px/1 B;position:relative;overflow:hidden;box-shadow:0 10px 0 #0b1422}
.flip:after{content:'';position:absolute;left:0;right:0;top:50%;height:4px;background:#0F1A2B}
.colon{font:800 200px/250px B;color:#FF6A13}"""
    js = f"""const tgt='{hhmm}';for(let i=0;i<4;i++){{const el=document.querySelector('#f'+i+' span');const lock=1.0+i*0.45;
  if(t<lock){{el.textContent=Math.floor((t*23+i*7))%10;el.parentNode.style.transform=`scaleY(${{0.92+0.08*Math.abs(Math.cos(t*23))}})`;el.parentNode.style.color='#C9D1DD'}}
  else{{el.textContent=tgt[i];const p=ease((t-lock)/0.25);el.parentNode.style.transform=`scaleY(${{0.9+0.1*p}})`;el.parentNode.style.color=t>2.6?'#FF6A13':'#fff'}}}}
  slide('.sub',2.7,0.25);"""
    return "Flip-klok", body, js, css


def idea2(day, d):  # avond-tijdlijn
    s = min(r["dt"] for r in d).replace(minute=0)
    e = max(r["end"] for r in d)
    e = e.replace(minute=0) + timedelta(hours=1)
    span = (e - s).total_seconds()
    W = 900
    x = lambda t: (t - s).total_seconds() / span * W
    hours = []
    h = s
    while h <= e:
        hours.append(f"<div class=tick style='left:{x(h):.0f}px'><span>{h:%H}:00</span></div>")
        h += timedelta(hours=1)
    lanes = "".join(f"<div class=lane style='top:{120 + i * 190}px'><div class=lbl><span style='font-family:E;color:#FF6A13'>{r['em']}</span> {escape(r['t'])}</div>"
                    f"<div class=blk data-w='{x(r['end']) - x(r['dt']):.0f}' style='left:{x(r['dt']):.0f}px'><b>{r['dt']:%H:%M}</b> {escape(r['z'].split(' /')[0])}</div></div>"
                    for i, r in enumerate(d[:5]))
    body = f"""<div class=tl style="position:absolute;top:640px;left:90px;width:{W}px;height:{140 + 190 * min(5, len(d))}px">
<div class=axis></div>{''.join(hours)}{lanes}<div class=now></div></div>"""
    css = """.axis{position:absolute;left:0;right:0;top:60px;height:4px;background:#ffffff44}
.tick{position:absolute;top:40px;width:2px;height:44px;background:#ffffff55}.tick span{position:absolute;top:-44px;left:-40px;width:80px;text-align:center;font:700 34px B;color:#C9D1DD}
.lane{position:absolute;left:0;right:0;height:170px}.lbl{font:700 36px I;margin-bottom:14px;white-space:nowrap}
.blk{position:absolute;top:60px;height:84px;background:#FF6A13;color:#0F1A2B;border-radius:18px;padding:0 20px;display:flex;align-items:center;gap:12px;font:600 30px I;white-space:nowrap;overflow:hidden;width:0}
.blk b{font:800 46px B}.now{position:absolute;top:50px;width:24px;height:24px;margin-left:-12px;border-radius:50%;background:#fff;box-shadow:0 0 0 10px #FF6A1355}"""
    js = """document.querySelectorAll('.blk').forEach((b,i)=>{const p=ease((t-0.9-0.45*i)/0.7);b.style.width=(p*+b.dataset.w)+'px';});
  slide('.lbl',0.7,0.45);const n=document.querySelector('.now');const q=Math.min(Math.max((t-2.8)/2.6,0),1);n.style.left=(q*900)+'px';n.style.opacity=t>2.8?1:0;"""
    return "Avond-tijdlijn", body, js, css


def idea3(day, d):  # eindtijden
    extra = lambda r: f"<span class=end>{ARROW} klaar om ±{r['end']:%H:%M}</span>"
    body = f"<div class=list>{rows_html(d[:5], extra)}</div><div class=foot>Plan je avond: zo laat ben je klaar</div>"
    css = """.end{display:block;font:700 34px I;color:#FF6A13;margin-top:10px;opacity:0}
.foot{position:absolute;left:70px;right:70px;top:1520px;text-align:center;font:600 40px I;color:#C9D1DD;opacity:0}"""
    js = """slide('.row',0.6,0.35);document.querySelectorAll('.end').forEach((el,i)=>{el.style.opacity=ease((t-2.2-0.4*i)/0.4)});
  document.querySelector('.foot').style.opacity=ease((t-3.8)/0.5);"""
    return "Eindtijden (klaar om ±…)", body, js, css


def overlaps(d):
    return [(a, b) for a, b in zip(d, d[1:]) if b["dt"] < a["end"]]


def idea4(day, d):  # zap-tip
    ov = overlaps(d)
    if ov:
        a, b = ov[0]
        tip = (f"<div class=warn>!</div><div><div class=tt>Ze overlappen!</div><div class=tx>{a['dt']:%H:%M} en {b['dt']:%H:%M} lopen door elkaar."
               f"<br>Zappen tussen <b>{escape(a['z'].split(' /')[0])}</b> en <b>{escape(b['z'].split(' /')[0])}</b></div></div>")
    else:
        tip = "<div class=warn>✓</div><div><div class=tt>Geen overlap</div><div class=tx>Je kunt alles achter elkaar kijken</div></div>"
    body = f"<div class=list>{rows_html(d[:5])}</div><div class=tip>{tip}</div>"
    css = """.tip{position:absolute;left:70px;right:70px;top:1330px;background:#FFD23F;color:#0F1A2B;border-radius:30px;padding:34px 36px;display:flex;gap:30px;align-items:center;opacity:0}
.warn{flex:none;width:96px;height:96px;border-radius:50%;background:#0F1A2B;color:#FFD23F;font:800 72px/96px B;text-align:center}
.tt{font:800 60px B;text-transform:uppercase}.tx{font:500 36px/1.35 I;margin-top:6px}"""
    js = """slide('.row',0.6,0.35);const tp=document.querySelector('.tip');const k=ease((t-2.4)/0.4);tp.style.opacity=k;
  tp.style.transform=`scale(${0.85+0.15*k}) rotate(${(1-k)*-4+Math.sin(Math.max(t-2.8,0)*9)*Math.max(0,1-(t-2.8))*2}deg)`;"""
    return "Zap-tip bij overlap", body, js, css


def topper(d):
    for r in d:
        if any(c in r["t"] for c in BIGCLUB) or r["sport"] in ("voetbal", "leeuwinnen", "f1"):
            return r
    return d[-1]


def idea5(day, d):  # voorspelling
    top = topper(d)
    home, _, away = top["t"].partition(" – ")
    body = f"""<div style="position:absolute;top:640px;left:70px;right:70px;text-align:center">
<div class=q>Jouw uitslag?</div>
<div class=m><span style="font-family:E;color:#FF6A13">{top['em']}</span> {top['dt']:%H:%M} · {escape(top['z'])}</div>
<div class=sc><div class=tm>{escape(home)}</div><div class=box><span id=s1></span><i class=cur></i></div><div class=dash>–</div><div class=box><span id=s2></span></div><div class=tm>{escape(away or '')}</div></div>
<div class=cta><svg width=60 height=60 viewBox='0 0 24 24'><path d='M12 4v14M6 13l6 6 6-6' stroke='#0F1A2B' stroke-width='3' fill='none' stroke-linecap='round'/></svg> Zet 'm in de reacties</div></div>"""
    css = """.q{font:800 150px/1 B;text-transform:uppercase;color:#FF6A13;opacity:0}.m{font:600 40px I;color:#C9D1DD;margin-top:24px;opacity:0}
.sc{display:flex;align-items:center;justify-content:center;gap:20px;margin-top:70px;opacity:0}.tm{font:800 54px/1.05 B;width:270px;text-transform:uppercase}
.box{width:150px;height:190px;border:5px solid #FF6A13;border-radius:24px;display:flex;align-items:center;justify-content:center;font:800 140px B;position:relative}
.cur{position:absolute;bottom:30px;width:70px;height:10px;background:#fff}.dash{font:800 100px B}
.cta{display:inline-flex;align-items:center;gap:16px;margin-top:90px;background:#FF6A13;color:#0F1A2B;font:800 64px B;padding:22px 50px;border-radius:999px;text-transform:uppercase;opacity:0}"""
    js = """const f=(s,a)=>document.querySelector(s).style.opacity=ease((t-a)/0.4);f('.q',0.5);f('.m',0.9);f('.sc',1.3);
  document.querySelector('.cur').style.opacity=(Math.floor(t*2.5)%2)?0:1;
  document.getElementById('s1').textContent=t>2.6?'?':'';document.getElementById('s2').textContent=t>3.0?'?':'';
  const c=document.querySelector('.cta');c.style.opacity=ease((t-3.4)/0.4);c.style.transform=`scale(${1+0.05*Math.sin(Math.max(t-3.8,0)*6)})`;"""
    return "Voorspelling als afsluiter", body, js, css


def idea6(day, d):  # topper
    top = topper(d)
    items = "".join(f"<div class='row{' top' if r is top else ''}'>{'<div class=badge>Topper van de dag</div>' if r is top else ''}"
                    f"<i class=em>{r['em']}</i><b>{r['dt']:%H:%M}</b><div><span class=n>{escape(r['t'])}</span><span class=z>{escape(r['z'])}</span></div></div>"
                    for r in d[:5])
    body = f"<div class=list>{items}</div>"
    css = """.row{position:relative}.top{border:5px solid #FFD23F;background:#FFD23F18}
.badge{position:absolute;top:-30px;right:26px;background:#FFD23F;color:#0F1A2B;font:800 34px B;letter-spacing:2px;text-transform:uppercase;padding:8px 22px;border-radius:999px;opacity:0}"""
    js = """slide('.row:not(.top)',0.6,0.35);const tp=document.querySelector('.top');const k=ease((t-1.6)/0.5);tp.style.opacity=k;
  const z=t<2.6?1:1+0.07*Math.sin(Math.min((t-2.6)/0.8,1)*Math.PI);tp.style.transform=`translateX(${(1-k)*140}px) scale(${z})`;
  tp.style.boxShadow=t>2.6?`0 0 ${40+30*Math.sin(t*5)}px #FFD23F66`:'none';document.querySelector('.badge').style.opacity=ease((t-2.6)/0.3);"""
    return "Topper van de dag", body, js, css


def render(day):
    from playwright.sync_api import sync_playwright
    d = data(day)
    if not d:
        sys.exit("geen wedstrijden met tijd")
    tmp = ROOT / "social" / ".ideas"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    n = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for i, fn in enumerate([idea1, idea2, idea3, idea4, idea5, idea6], 1):
            title, body, js, css = fn(day, d)
            f = tmp / f"i{i}.html"
            f.write_text(shell(day, i, title, body, js, css), encoding="utf-8")
            pg.goto(f.as_uri())
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(200)
            for k in range(int(SEG * FPS)):
                pg.evaluate(f"frame({k / FPS})")
                pg.screenshot(path=str(tmp / f"f{n:05d}.jpg"), type="jpeg", quality=88)
                if k == int(5.0 * FPS):
                    shutil.copy(tmp / f"f{n:05d}.jpg", tmp / f"still{i}.jpg")
                n += 1
        b.close()
    wav = music.write_wav(music.track(reel.style_for(day), n / FPS), tmp / "m.wav")
    out = ROOT / "social" / "reels" / f"ideeen-{day}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "f%05d.jpg"), "-i", str(wav),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)
    sheet = out.with_suffix(".jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "still%d.jpg"), "-vf", "scale=360:-1,tile=6x1:padding=12:color=white",
                    "-frames:v", "1", str(sheet)], check=True)
    return out, sheet


if __name__ == "__main__":
    day = datetime.strptime(sys.argv[1], "%Y-%m-%d").date() if len(sys.argv) > 1 else datetime.now(reel.NL).date()
    print(render(day))
