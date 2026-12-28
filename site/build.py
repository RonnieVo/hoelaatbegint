"""Bouwt de complete statische site van hoelaatbegint.nl uit data/*.json.

Gebruik:  python site/build.py            -> bouwt naar dist/
          python site/build.py --og       -> maakt ook de deelafbeeldingen (Playwright nodig)

Wordt elke 15 minuten automatisch gedraaid door .github/workflows/update.yml.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, BaseLoader

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
NL = ZoneInfo("Europe/Amsterdam")
UTC = timezone.utc
CONFIG = json.loads((ROOT / "site" / "config.json").read_text(encoding="utf-8"))
BASE = CONFIG["base_url"].rstrip("/")

DAYS = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
          "september", "oktober", "november", "december"]
# Volgorde op zoekvolume (DataForSEO, NL, nov 2026; zie data/keywords.json):
# F1 657k > clubvoetbal 311k > darts 217k > schaatsen 157k > Oranje 49k > veldrijden 31k > handbal 24k > Leeuwinnen 14k > hockey 7k
SPORTS = {
    "f1": {"name": "Formule 1", "page": "formule-1", "minutes": 120},
    "clubs": {"name": "Clubs", "page": "clubs", "minutes": 120},
    "darts": {"name": "Darts", "page": "wk-darts", "minutes": 240},
    "schaatsen": {"name": "Schaatsen", "page": "schaatsen", "minutes": 240},
    "voetbal": {"name": "Oranje", "page": "nederlands-elftal", "minutes": 120},
    "veldrijden": {"name": "Veldrijden", "page": "veldrijden", "minutes": 75},
    "handbal": {"name": "Handbal", "page": "ek-handbal-vrouwen", "minutes": 100},
    "leeuwinnen": {"name": "Leeuwinnen", "page": "oranje-leeuwinnen", "minutes": 120},
    "hockey": {"name": "Hockey", "page": "hockey", "minutes": 90},
    "glory": {"name": "Glory", "page": "glory", "minutes": 240},
    "ufc": {"name": "UFC", "page": "ufc", "minutes": 180},
    "boksen": {"name": "Boksen", "page": "rico-verhoeven", "minutes": 240},
}
# Vechterspagina's: elk gevecht (Glory/UFC/boksen) met deze naam komt ook op /<slug>/
FIGHTERS = {"rico-verhoeven": "Rico Verhoeven", "reinier-de-ridder": "Reinier de Ridder"}
# Hoofdmenu: per sport een uitklapmenu met de subpagina's waar zoekvolume op zit. De rest onder "Meer sporten".
NAV = [
    ("f1", "Formule 1", [("Alle F1-tijden", "/formule-1/"), ("Formule 1 vandaag", "/formule-1/vandaag/"),
                         ("F1 kalender 2027", "/formule-1/kalender/"), ("F1 stand", "/formule-1/stand/"), ("Formule 1 op tv", "/formule-1/op-tv/"), ("Formule 1 kijken", "/formule-1-kijken/")]),
    ("clubs", "Voetbal", [("Voetbal vandaag", "/voetbal/vandaag/"), ("Voetbal op tv", "/voetbal/op-tv/"),
                          ("Eredivisie programma", "/eredivisie/"), ("KNVB Beker", "/knvb-beker/"), ("Ajax", "/ajax/"), ("Feyenoord", "/feyenoord/"), ("PSV", "/psv/"),
                          ("AZ", "/az/"), ("FC Twente", "/fc-twente/"), ("FC Utrecht", "/fc-utrecht/"), ("Alle clubs", "/clubs/")]),
    ("darts", "Darts", [("WK darts schema", "/wk-darts/"), ("Darts vandaag", "/darts/vandaag/"),
                        ("Darts op tv", "/darts/op-tv/"), ("Alle darttoernooien", "/pdc-toernooien/"), ("Nederlanders op het WK", "/wk-darts/#nederlanders"), ("Darts kijken", "/darts-kijken/")]),
    ("schaatsen", "Schaatsen", [("Schaatsprogramma", "/schaatsen/"), ("Schaatsen vandaag", "/schaatsen/vandaag/"),
                                ("Schaatsen op tv", "/schaatsen/op-tv/")]),
    ("voetbal", "Oranje", [("Programma Oranje", "/nederlands-elftal/"), ("EK 2028", "/ek-2028/"),
                           ("Oranje Leeuwinnen", "/oranje-leeuwinnen/")]),
]
MORE_NAV = [("veldrijden", "Veldrijden", "/veldrijden/"), ("glory", "Glory", "/glory/"), ("ufc", "UFC", "/ufc/"),
            ("handbal", "Handbal", "/ek-handbal-vrouwen/"), ("hockey", "Hockey", "/hockey/")]
SPORT_EMOJI = {"clubs": "\u26BD", "voetbal": "\u26BD", "leeuwinnen": "\U0001F981", "f1": "\U0001F3CE", "darts": "\U0001F3AF",
               "schaatsen": "\u26F8", "veldrijden": "\U0001F6B4", "handbal": "\U0001F93E", "hockey": "\U0001F3D1",
               "glory": "\U0001F94A", "ufc": "\U0001F94A", "boksen": "\U0001F94A"}

ICONS = {
    "glory": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linejoin="round"><path d="M7 11V7a4 4 0 0 1 4-4h3a4 4 0 0 1 4 4v6a5 5 0 0 1-5 5H9a4 4 0 0 1-4-4v-1.5A1.5 1.5 0 0 1 6.5 11z"/><path d="M8 21h8" stroke="#FF6A13"/><path d="M10 11h5" stroke="#FF6A13"/></svg>',
    "boksen": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linejoin="round"><path d="M7 11V7a4 4 0 0 1 4-4h3a4 4 0 0 1 4 4v6a5 5 0 0 1-5 5H9a4 4 0 0 1-4-4v-1.5A1.5 1.5 0 0 1 6.5 11z"/><path d="M8 21h8" stroke="#FF6A13"/></svg>',
    "ufc": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linejoin="round"><path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/><path d="M9 9v4a3 3 0 0 0 6 0V9" stroke="#FF6A13"/></svg>',
    "darts": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="#FF6A13" stroke="none"/></svg>',
    "voetbal": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 4.5h-5L8 10z" fill="#FF6A13" stroke="none"/></svg>',
    "leeuwinnen": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 4.5h-5L8 10z" fill="#FF6A13" stroke="none"/><path d="M17 3.5l1.5 1.5M19.5 7.5h1.5" stroke="#FF6A13"/></svg>',
    "clubs": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8 12h8" stroke="#FF6A13"/></svg>',
    "handbal": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3.5 9c5 2 12 2 17 0M3.5 15c5-2 12-2 17 0" stroke="#FF6A13"/></svg>',
    "f1": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2"><path d="M5 21V4"/><path d="M5 4h14v9H5" /><path d="M5 4h4v3H5zM13 4h4v3h-4zM9 7h4v3H9zM5 10h4v3H5zM13 10h4v3h-4z" fill="#FF6A13" stroke="none"/></svg>',
    "hockey": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linecap="round"><path d="M15 3l-6 14c-.6 1.4-2 2-3.5 1.6"/><circle cx="17" cy="18" r="2.2" fill="#FF6A13" stroke="none"/></svg>',
    "schaatsen": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linecap="round"><path d="M6 4h5v6l6 2c1.5.5 2 1.5 2 3H6z"/><path d="M4 19h16" stroke="#FF6A13"/></svg>',
    "veldrijden": '<svg viewBox="0 0 24 24" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linecap="round"><circle cx="6" cy="16" r="4"/><circle cx="18" cy="16" r="4"/><path d="M6 16l4-8h5l3 8M10 8l2 8" stroke="#FF6A13"/></svg>',
}
for _k, _v in SPORTS.items():
    _v["key"] = _k
CAL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>'
BELL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8M10 20a2 2 0 0 0 4 0"/></svg>'
IG_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>'
SHARE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/></svg>'


# ------------------------------------------------------------------ helpers
def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def d_label(d, year=False):
    s = f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"
    return s + (f" {d.year}" if year else "")


def range_label(a, b):
    if a == b:
        return d_label(a)
    if a.month == b.month:
        return f"{a.day} t/m {b.day} {MONTHS[a.month - 1]}"
    return f"{a.day} {MONTHS[a.month - 1]} t/m {b.day} {MONTHS[b.month - 1]}"


def prep(e, broadcasters, now):
    e = dict(e)
    if e.get("start"):
        dt = datetime.fromisoformat(e["start"].replace("Z", "+00:00"))
        loc = dt.astimezone(NL)
        e["dt"], e["local"] = dt, loc
        e["time"] = loc.strftime("%H:%M")
        e["day"] = loc.date()
        e["day_label"] = d_label(loc.date())
        e["end_day"] = loc.date()
        e["end_dt"] = dt + timedelta(minutes=SPORTS[e["sport"]]["minutes"])
        if e["sport"] in END_SPORTS and not e.get("round", "").lower().startswith(("loting", "training", "vrije training")):
            e["end_label"] = e["end_dt"].astimezone(NL).strftime("%H:%M")  # schatting incl. rust/pauzes (uniek: 'hoe laat is het afgelopen')
    else:
        a = date.fromisoformat(e["date"])
        b = date.fromisoformat(e.get("end_date", e["date"]))
        e["day"], e["end_day"] = a, b
        e["dt"] = datetime(a.year, a.month, a.day, tzinfo=NL).astimezone(UTC)
        e["end_dt"] = datetime(b.year, b.month, b.day, 23, 59, tzinfo=NL).astimezone(UTC)
        e["time"] = None
        e["day_label"] = range_label(a, b) if b != a else d_label(a)
    e["is_range"] = e["end_day"] != e["day"]
    # Automatische wedstrijdpagina voor elke Nederlandse wedstrijd met een vaste tijd en tegenstander
    if not e.get("page") and e.get("start") and e.get("nl") and (e.get("away") or e.get("participants")) and " – " in e["title"]:
        e["page"] = f"{slugify(e['title'])}-{e['day'].isoformat()}"
    if not e.get("page") and e["sport"] == "f1" and e.get("start") and e["title"].startswith("GP") and ":" not in e["title"]:
        e["page"] = f"{slugify(e['title'])}-{e['day'].year}"
        e.setdefault("h1", f"Hoe laat begint de {e['title']} {e['day'].year}?")
    # Gevechtsavond (Glory/UFC): eigen pagina op de naam van het evenement, want daar zit het zoekvolume ('glory collision 10', 'ufc 335')
    if not e.get("page") and e["sport"] in ("glory", "ufc") and e.get("start") and "main card" in (e.get("round") or "").lower():
        ev_name, _, main = e["title"].partition(":")
        e["page"] = slugify(ev_name)
        e.setdefault("h1", f"Hoe laat begint {ev_name.strip()}?")
        e.setdefault("seo_title", f"{ev_name.strip()} hoe laat?{(' ' + main.strip() + ':') if main else ''} aanvang en waar kijken")
    _am = amateur_sides(e) if e.get("page") else []
    if len(_am) == 1 and not e.get("h1"):
        _pro = [x.strip() for x in e["title"].split("–") if x.strip() != _am[0]][0]
        e["h1"] = f"Hoe laat speelt {_am[0]} tegen {_pro}?"
        e.setdefault("seo_title", f"Hoe laat speelt {_am[0]} tegen {_pro}? KNVB Beker {short_day(e['day'])}, {e['time']}")
    e["amateur"] = _am
    if not e.get("h1") and e["sport"] == "clubs" and {_t.strip() for _t in e["title"].split("–")} == {"Feyenoord", "Ajax"}:
        e["h1"] = f"Hoe laat begint de Klassieker {e['title']}?"
    e["tv"] = broadcasters.get(e.get("broadcaster", ""), {}).get("name")
    e["tv_detail"] = e.get("tv_detail") or e["tv"]
    # Alleen linken naar een wedstrijdpagina die ook gebouwd wordt (vaste tijd); anders naar de sportpagina
    e["url"] = f"/wedstrijd/{e['page']}/" if e.get("page") and e.get("start") else f"/{SPORTS[e['sport']]['page']}/"
    e["sport_name"] = SPORTS[e["sport"]]["name"]
    e["upcoming"] = e["end_dt"] >= now - timedelta(hours=3)
    e["meta"] = " · ".join(x for x in [e.get("round"), e.get("city"), e["tv_detail"]] if x)
    return e


ORGANIZERS = {"f1": ("Formula 1", "https://www.formula1.com"), "darts": ("PDC", "https://www.pdc.tv"),
              "schaatsen": ("ISU", "https://www.isu.org"), "veldrijden": ("UCI", "https://www.uci.org"),
              "handbal": ("EHF", "https://www.eurohandball.com"), "hockey": ("FIH", "https://www.fih.hockey"),
              "voetbal": ("UEFA", "https://www.uefa.com"), "leeuwinnen": ("UEFA", "https://www.uefa.com"),
              "glory": ("Glory Kickboxing", "https://glorykickboxing.com"), "ufc": ("UFC", "https://www.ufc.com")}  # boksen: per gevecht verschillend


def organizer(e):
    rnd = (e.get("round") or "").lower()
    if e["sport"] == "clubs":
        if "league" in rnd:
            return ("UEFA", "https://www.uefa.com")
        if "beker" in rnd:
            return ("KNVB", "https://www.knvb.nl")
        return ("Eredivisie", "https://eredivisie.nl")
    if "loting" in rnd or "kwalificatie" in rnd:
        return ("UEFA", "https://www.uefa.com")
    return ORGANIZERS.get(e["sport"])


# Amateurclubs in de KNVB Beker: hun bekerduel krijgt een eigen, indexeerbare pagina (lokaal zoekvolume + clubs/kranten delen het)
AMATEURS = {"afc", "purmersteijn", "vpv purmersteijn", "vvsb", "sc genemuiden", "genemuiden", "de treffers", "quick boys",
            "rkav volendam", "gvvv", "hsv hoek", "excelsior '31", "excelsior 31", "excelsior maassluis", "katwijk", "spakenburg", "ijsselmeervogels", "koninklijke hfc"}


def amateur_sides(e):
    if e.get("tournament") != "knvb-beker" or " – " not in e["title"]:
        return []
    return [x.strip() for x in e["title"].split("–") if x.strip().lower() in AMATEURS]


TOP_CLUBS = {"ajax", "feyenoord", "psv", "az", "fc twente", "twente"}
WEEKDAYS_SHORT = ["ma", "di", "wo", "do", "vr", "za", "zo"]
MONTHS_SHORT = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]


def short_day(d):
    return f"{WEEKDAYS_SHORT[d.weekday()]} {d.day} {MONTHS_SHORT[d.month - 1]}"


def indexable(e):
    """Alleen wedstrijden waar echt op gezocht wordt krijgen een indexeerbare pagina (rest: noindex, wel bruikbaar)."""
    if "index" in e:
        return bool(e["index"])
    if amateur_sides(e):
        return True
    rnd = (e.get("round") or "").lower()
    if e["sport"] in ("voetbal", "leeuwinnen", "handbal"):
        return True  # Oranje, Leeuwinnen, handbalsters, lotingen
    if e["sport"] == "f1":
        return ":" not in e["title"]  # de race zelf, niet elke sessie
    if e["sport"] in ("glory", "ufc"):
        return "main card" in rnd  # de pagina van de gevechtsavond
    if e["sport"] == "boksen":
        return True
    if e["sport"] == "clubs":
        if "champions league" in rnd or "finale" in rnd:
            return True
        teams = {(e.get("home") or "").lower(), (e.get("away") or "").lower()}
        if not e.get("home"):
            teams = {x.strip().lower() for x in e["title"].split("–")}
        return len(teams & TOP_CLUBS) == 2  # topduels zoals de Klassieker
    return "finale" in rnd


def eredivisie_rounds(events):
    """Eredivisie per speelronde: {matchday: [events]} (ontdubbeld op dag + titel, gesorteerd op aftrap)."""
    rounds = {}
    for e in events:
        if e["sport"] == "clubs" and e.get("matchday") and "eredivisie" in (e.get("round") or "").lower():
            rounds.setdefault(int(e["matchday"]), {})[(e["day"], e["title"])] = e
    # alleen rondes waarvan het programma (vrijwel) compleet binnen is; verder vooruit levert de bron alleen de grote clubs
    return {n: sorted(v.values(), key=lambda x: (x["day"], x.get("start") or "9")) for n, v in sorted(rounds.items()) if len(v) >= 7}


def round_live(evs, now):
    """Een speelronde blijft online tot 3 dagen na de laatste wedstrijd."""
    ends = [e["end_dt"] if e.get("start") else datetime(e["day"].year, e["day"].month, e["day"].day, 23, tzinfo=NL) for e in evs]
    return max(ends) > now - timedelta(days=3)


def timeline(evs, day):
    """Tv-gids-tijdlijn: per zender een rij met blokken op tijd (alleen tijden met zender)."""
    evs = [e for e in evs if e.get("start") and e.get("tv") and e["day"] == day]
    if not evs:
        return None
    first = min(e["local"].hour for e in evs)
    last = max(min(24, e["local"].hour + (SPORTS[e["sport"]]["minutes"] + e["local"].minute + 59) // 60) for e in evs)
    start_h = max(0, first - 1)
    end_h = min(24, max(last, start_h + 6))
    span = (end_h - start_h) * 60
    rows = {}
    for e in evs:
        ch = re.split(r" en |, ", e["tv_detail"])[0]
        m0 = (e["local"].hour - start_h) * 60 + e["local"].minute
        dur = min(SPORTS[e["sport"]]["minutes"], span - m0)
        rows.setdefault(ch, []).append({"e": e, "left": round(m0 / span * 100, 2), "width": round(max(dur, 30) / span * 100 - 0.4, 2)})
    hours = [{"label": f"{h:02d}:00", "left": round((h - start_h) * 60 / span * 100, 2)} for h in range(start_h, end_h, 1 if end_h - start_h <= 8 else 2)]
    start_iso = datetime(day.year, day.month, day.day, start_h, tzinfo=NL).isoformat()
    return {"rows": [{"name": k, "blocks": v} for k, v in sorted(rows.items(), key=lambda kv: kv[1][0]["e"]["dt"])],
            "hours": hours, "span": span, "start_iso": start_iso}


_sf = ROOT / "data" / "f1_standings.json"
F1_DRIVERS = json.loads(_sf.read_text(encoding="utf-8")).get("drivers", []) if _sf.exists() else []


_bf = ROOT / "data" / "broadcasters.json"
BROADCASTERS = json.loads(_bf.read_text(encoding="utf-8")) if _bf.exists() else {}


def jsonld_event(e):
    if not e.get("start"):
        return None
    og = e.get("tournament") if (ROOT / "site" / "og" / f"{e.get('tournament')}.png").exists() else "default"
    desc = (f"{e['title']} begint {e['day_label']} om {e['time']} Nederlandse tijd"
            + (f" in {e['city']}" if e.get("city") else "") + (f", live op {e['tv_detail']}" if e.get("tv") else "") + ".")
    address = {"@type": "PostalAddress", "addressLocality": e.get("city") or e.get("venue") or "Onbekend"}
    data = {
        "@context": "https://schema.org", "@type": "SportsEvent", "name": e["title"],
        "startDate": e["local"].isoformat(), "endDate": e["end_dt"].astimezone(NL).isoformat(),
        "eventStatus": {"gepland": "https://schema.org/EventScheduled", "verplaatst": "https://schema.org/EventRescheduled",
                        "afgelast": "https://schema.org/EventCancelled"}.get(e.get("status", "gepland"), "https://schema.org/EventScheduled"),
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "sport": {"clubs": "Voetbal", "voetbal": "Voetbal", "leeuwinnen": "Voetbal", "glory": "Kickboksen", "ufc": "MMA", "boksen": "Boksen"}.get(e["sport"], e["sport_name"]),
        "location": {"@type": "Place", "name": e.get("venue") or e.get("city") or e["title"], "address": address},
        "image": [f"{BASE}/assets/og/{og}.png"],
        "description": desc,
        "url": BASE + e["url"],
        "inLanguage": "nl-NL",
    }
    if e.get("status") == "verplaatst":  # EventRescheduled mag van Google alleen mét previousStartDate
        prev = e.get("previous_start")
        if prev and prev != e["start"]:
            data["previousStartDate"] = datetime.fromisoformat(prev.replace("Z", "+00:00")).astimezone(NL).isoformat()
        elif "football-data" in (e.get("confirmed_by") or []) or "api-football" in (e.get("confirmed_by") or []):
            data["eventStatus"] = "https://schema.org/EventPostponed"  # uitgesteld, nieuwe datum onbekend
        else:
            data["eventStatus"] = "https://schema.org/EventScheduled"
    org = organizer(e)
    if org:
        data["organizer"] = {"@type": "Organization", "name": org[0], "url": org[1]}
    if not e.get("home") and " – " in e["title"] and e["sport"] in ("clubs", "voetbal", "leeuwinnen", "handbal", "hockey"):
        e = {**e, "home": e["title"].split(" – ")[0].strip(), "away": e["title"].split(" – ")[1].split(":")[0].strip()}
    if e.get("home") and e.get("away"):
        data["homeTeam"] = {"@type": "SportsTeam", "name": e["home"]}
        data["awayTeam"] = {"@type": "SportsTeam", "name": e["away"]}
        data["competitor"] = [data["homeTeam"], data["awayTeam"]]
        data["performer"] = data["competitor"]
    elif e.get("participants"):
        data["performer"] = [{"@type": "Person", "name": p} for p in e["participants"]]
    elif e["sport"] == "f1" and F1_DRIVERS:  # coureurs van dit seizoen (uit de WK-stand)
        data["performer"] = [{"@type": "Person", "name": d["name"]} for d in F1_DRIVERS]
    # Geen geneste superEvent/subEvent: Google ziet die als losse evenementen zonder location/startDate (kritieke fout).
    # De tv-zender staat in de description; het toernooi in de naam van de wedstrijdpagina.
    if e.get("round"):
        data["description"] = desc.rstrip(".") + f" ({e['round']})."
    w = watch_info(e, BROADCASTERS.get(e.get("broadcaster", ""), {}))
    if w and w["free"] is not None:
        data["isAccessibleForFree"] = w["free"]  # gratis te zien op tv/stream (direct op het evenement, geen geneste BroadcastEvent)
    return data


def watch_info(e, b):
    """Zo kijk je deze wedstrijd: gratis of betaald en hoe, uit de gecontroleerde zenderinfo in broadcasters.json.
    free: True (gratis), False (betaald/abonnement), None (onbekend/geen uitzending)."""
    key = e.get("broadcaster")
    if not e.get("tv") or not b.get("watch"):
        return None
    det = (e.get("tv_detail") or "").lower()
    rnd = (e.get("round") or "").lower()
    free, label, text = None, "", ""
    if key == "nos":
        free, label = True, "Gratis"
        text = (f"{e['title']} is gratis te zien bij de NOS: live op " + (e["tv_detail"] if e["tv_detail"] != "NOS" else "NPO 1, 2 of 3")
                + " en online via NPO Start of de NOS-app. Je hebt geen abonnement nodig.")
    elif key == "ziggo" and e["sport"] == "clubs" and "league" in rnd:
        free, label = True, "Gratis"
        text = (f"Deze Europese wedstrijd van een Nederlandse club is voor iedereen gratis te zien via Ziggo Sport Free in de Ziggo GO-app, ook zonder Ziggo. "
                f"Ziggo-klanten kijken ook op tv via Ziggo Sport (kanaal 14).")
    elif key == "ziggo" and "youtube" in det:
        free, label = True, "Gratis"
        text = (f"{e['title']} is gratis live te zien via het YouTube-kanaal van Ziggo Sport; daarvoor heb je geen abonnement nodig. "
                f"Met Ziggo Sport Totaal kijk je ook via de Ziggo Sport-zenders en de app.")
    elif key == "ziggo":
        free, label = False, "Ziggo of Ziggo Sport Totaal"
        text = (f"Live op {e['tv_detail']}. Ziggo-klanten kijken Ziggo Sport op kanaal 14 en in de Ziggo GO-app; voor alle Ziggo Sport-zenders heb je "
                f"Ziggo Sport Totaal nodig, dat bij alle tv-aanbieders te koop is.")
    elif key == "espn":
        if "espn 1" in det:
            free, label = False, "In het basispakket"
            text = "Live op ESPN 1. Die zender zit bij vrijwel elke tv-aanbieder in het basispakket, dus je hoeft er meestal niets extra voor te betalen."
        elif re.search(r"espn [234]", det):
            free, label = False, "ESPN Compleet"
            text = (f"Live op {e['tv_detail']}. Daarvoor heb je ESPN Compleet nodig. Bij Ziggo en DELTA zit dat standaard in het tv-pakket, "
                    f"bij andere aanbieders is het een extra pakket.")
        else:
            free, label = False, "ESPN"
            text = ("Live op ESPN. Staat de wedstrijd op ESPN 1, dan zit die bij vrijwel elke tv-aanbieder in het basispakket; op ESPN 2, 3 of 4 heb je "
                    "ESPN Compleet nodig (bij Ziggo en DELTA standaard in het pakket). Welk kanaal het wordt, maakt ESPN kort van tevoren bekend.")
    elif key == "kijk":
        free, label = False, "Pay-per-view"
        text = f"Live op {e['tv_detail']}. Je koopt op KIJK een pay-per-view-ticket voor de avond." + (" De voorrondes zijn ook gratis op Veronica." if "veronica" in det else "")
    else:
        free, label = False, "Abonnement"
        text = f"Live op {e['tv_detail']}. {b['watch']}"
    return {"free": free, "label": label, "text": text, "official": b.get("official"), "name": b.get("name"), "checked": b.get("checked")}


# Dunne pagina's buiten de index (4-12-2026, scaled-content voorkomen). Clubs van 2-12 gefaseerd terugzetten
# (max ±2 per week, pas met eigen inhoud); zie CLAUDE.md 'Kwaliteit boven aantal'.
THIN_NOINDEX = {"/ado-den-haag/", "/sc-cambuur/", "/excelsior/", "/fortuna-sittard/", "/pec-zwolle/", "/sparta-rotterdam/",
                "/telstar/", "/willem-ii/", "/hockey/vandaag/", "/veldrijden/vandaag/", "/voetbal/vandaag/", "/agenda/", "/privacy/"}
EMPTY_NOINDEX = {"/pdc-toernooien/", "/reinier-de-ridder/"}  # Rico bewust wel: groot zoekvolume, feiten over laatste gevecht
THIN_NOINDEX = THIN_NOINDEX | {"/boksen/"}  # 10-12: alleen thuis voor losse boksgevechten (Fury – Joshua); de wedstrijdpagina zelf is wel indexeerbaar

# Sporten met een voorspelbare duur: alleen daar tonen we 'afgelopen rond ±HH:MM' (darts/schaatsen/vechtsport niet: te wisselend)
END_SPORTS = {"clubs", "voetbal", "leeuwinnen", "handbal", "hockey", "f1"}


def match_faq(e, b, more, t_name=None):
    """Vragen en antwoorden per wedstrijdpagina, alleen uit de gegevens die we hebben (niets verzonnen)."""
    name = e["h1"][len("Hoe laat begint "):].rstrip("?") if (e.get("h1") or "").startswith("Hoe laat begint ") else e["title"]
    if name.lower().startswith("de klassieker "):
        name = e["title"]
    faq = [[f"Wie won {name}?", f"{e['result']}."]] if e.get("result") and e.get("sport") in ("boksen", "glory", "ufc") else []
    faq += [[f"Hoe laat begint {name}?",
            f"{name} begint {e['day_label']} {e['day'].year} om {e['time']} Nederlandse tijd" + (f" in {e['city']}" if e.get("city") else "") + "."
            + (f" {e['time_note'][0].upper() + e['time_note'][1:]}." if e.get("time_note") else "")
            + "".join(f" De uitzending begint al om {x['time']} met de {x['round'].lower()}." for x in more[:1]
                      if x["day"] == e["day"] and x["dt"] < e["dt"] and x.get("round") and e["sport"] in ("glory", "ufc", "boksen"))]]
    if e.get("end_label"):
        faq.append([f"Hoe laat is {name} afgelopen?",
                    f"Reken op ongeveer {e['end_label']} Nederlandse tijd. Dat is een schatting op basis van de gebruikelijke speelduur inclusief rust"
                    + (" en eventuele verlenging niet meegerekend." if e["sport"] in ("clubs", "voetbal", "leeuwinnen") else ".")])
    w = watch_info(e, b)
    if w:
        faq.append([f"Op welke zender is {name} te zien?", w["text"]])
        if w["free"] is not None:
            faq.append([f"Is {name} gratis te zien?", ("Ja. " if w["free"] else "Nee. ") + w["text"]])
    elif e.get("tv"):
        paid = b.get("paid")
        faq.append([f"Op welke zender is {name} te zien?",
                    f"Live op {e['tv_detail']}." + (" Daarvoor koop je een pay-per-view-ticket." if "pay-per-view" in (e["tv_detail"] or "").lower()
                                                   else " Daarvoor heb je een abonnement nodig." if paid else " Gratis te zien." if paid is False else "")])
    else:
        faq.append([f"Op welke zender is {name} te zien?", "Er is (nog) geen Nederlandse uitzending bekend. Zodra een zender het oppakt, staat het hier."])
    if e["sport"] in ("f1", "ufc", "boksen") or "(" in (e.get("city") or ""):  # alleen als er in het buitenland wordt gespeeld
        faq.append(["Is die tijd in Nederlandse tijd?", f"Ja. Alle tijden op hoelaatbegint.nl zijn Nederlandse tijd, ook als er in een andere tijdzone wordt gespeeld. {e['time']} is dus de tijd op je klok in Nederland."])
    after = [x for x in more if x["dt"] > e["dt"]]
    if after:
        nx = after[0]
        faq.append([f"Wat staat er hierna op het programma{' (' + t_name + ')' if t_name else ''}?", f"{nx['title']}, {nx['day_label']}" + (f" om {nx['time']}" if nx.get("time") else "") + "."])
    return faq


# ------------------------------------------------------------------ ICS
def ics_escape(s):
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def ics(events, name):
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hoelaatbegint.nl//NL", "CALSCALE:GREGORIAN",
           "METHOD:PUBLISH", f"X-WR-CALNAME:{ics_escape(name)}", "X-WR-TIMEZONE:Europe/Amsterdam",
           "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    for e in events:
        out += ["BEGIN:VEVENT", f"UID:{e['id']}@hoelaatbegint.nl", f"DTSTAMP:{stamp}"]
        if e.get("start"):
            out.append("DTSTART:" + e["dt"].strftime("%Y%m%dT%H%M%SZ"))
            out.append("DTEND:" + e["end_dt"].strftime("%Y%m%dT%H%M%SZ"))
        else:
            out.append("DTSTART;VALUE=DATE:" + e["day"].strftime("%Y%m%d"))
            out.append("DTEND;VALUE=DATE:" + (e["end_day"] + timedelta(days=1)).strftime("%Y%m%d"))
        summary = e["title"] + (f" ({e['tv']})" if e.get("tv") else "")
        out.append("SUMMARY:" + ics_escape(summary))
        desc = " · ".join(x for x in [e.get("round"), e.get("time_note"), e.get("note"),
                                       f"Meer info: {BASE}{e['url']}"] if x)
        out.append("DESCRIPTION:" + ics_escape(desc))
        if e.get("city"):
            out.append("LOCATION:" + ics_escape(", ".join(x for x in [e.get("venue"), e.get("city")] if x)))
        out.append(f"URL:{BASE}{e['url']}")
        if e.get("start"):
            out += ["BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", "DESCRIPTION:" + ics_escape(e["title"] + " begint over 30 minuten"), "END:VALARM"]
        out.append("END:VEVENT")
    out.append("END:VCALENDAR")
    lines = []
    for line in out:  # vouwen op 75 octets
        b = line.encode()
        while len(b) > 74:
            cut = 74
            while (b[cut] & 0xC0) == 0x80:
                cut -= 1
            lines.append(b[:cut].decode())
            b = b" " + b[cut:]
        lines.append(b.decode())
    return "\r\n".join(lines) + "\r\n"


# ------------------------------------------------------------------ templates
BASE_TPL = r"""<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title }}</title>
<meta name="description" content="{{ description }}">
<link rel="canonical" href="{{ base }}{{ path }}">
<meta name="robots" content="{{ 'index' if index else 'noindex' }},follow,max-image-preview:large">
<meta property="og:type" content="website"><meta property="og:locale" content="nl_NL">
<meta property="og:site_name" content="hoelaatbegint.nl"><meta property="og:title" content="{{ title }}">
<meta property="og:description" content="{{ description }}"><meta property="og:url" content="{{ base }}{{ path }}">
<meta property="og:image" content="{{ base }}/assets/og/{{ og }}.png"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0E1A2B">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/assets/logo.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/assets/favicon-192.png">
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/inter-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css?v={{ version }}">
{% for ld in jsonld %}<script type="application/ld+json">{{ ld|safe }}</script>
{% endfor %}{% if cfg.cloudflare_analytics_token %}<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token": "{{ cfg.cloudflare_analytics_token }}"}'></script>{% endif %}
{% if cfg.plausible_domain %}<script defer data-domain="{{ cfg.plausible_domain }}" src="https://plausible.io/js/script.outbound-links.tagged-events.js"></script>{% endif %}
{% if cfg.onesignal_app_id %}<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>
<script>window.OneSignalDeferred=window.OneSignalDeferred||[];OneSignalDeferred.push(async function(O){await O.init({appId:"{{ cfg.onesignal_app_id }}"});});</script>{% endif %}
</head>
<body>
<a class="skip" href="#main">Naar de inhoud</a>
<header class="site-head"><div class="wrap">
<a class="brand" href="/" aria-label="hoelaatbegint.nl, naar de homepage">{{ logo|safe }}<span>hoelaat<b>begint</b><i>.nl</i></span></a>
<div class="navbox"><nav class="nav" aria-label="Sporten">
<a class="today" href="/vandaag/">Vandaag</a>
{% for kind, key, label, x in nav_items %}{% if kind == "dd" %}{% set here = active_path in x|map(attribute=1)|list %}<details class="more dd{% if key in hot_keys %} hot{% endif %}"><summary{% if here %} aria-current="page"{% endif %}>{% if key in hot_keys %}<span class="promo-dot" aria-hidden="true"></span>{% endif %}{{ label }}</summary>
<div class="more-panel">{% for n, u in x %}<a href="{{ u }}"{% if u == active_path %} aria-current="page"{% endif %}>{% if loop.first %}<span class="mi">{{ icons[key]|safe }}</span>{% endif %}{{ n }}</a>{% endfor %}</div></details>
{% else %}<a class="promo" href="{{ x }}" title="{{ label }}: {{ 'vandaag' if key in hot_keys else 'binnenkort' }}"{% if x == active_path %} aria-current="page"{% endif %}>{% if key in hot_keys %}<span class="promo-dot" aria-hidden="true"></span>{% endif %}{{ label }}</a>
{% endif %}{% endfor %}<details class="more dd plain"><summary{% if active_path in more_items|map(attribute=2)|list %} aria-current="page"{% endif %}>Meer</summary>
<div class="more-panel">{% for key, n, u in more_items if key not in shown_keys %}<a href="{{ u }}"{% if u == active_path %} aria-current="page"{% endif %}><span class="mi">{{ icons[key]|safe }}</span>{{ n }}</a>{% endfor %}</div></details>
</nav><button class="nav-next" type="button" aria-label="Meer sporten"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M9 6l6 6-6 6"/></svg></button></div>{% if cfg.instagram_url %}<a class="ig" href="{{ cfg.instagram_url }}" rel="noopener" target="_blank" aria-label="Volg ons op Instagram">{{ ig|safe }}</a>{% endif %}
<button class="burger" type="button" aria-label="Menu" aria-expanded="false" aria-controls="sheet"><svg class="b-open" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg><svg class="b-close" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>
<div class="sheet" id="sheet" hidden><div class="wrap">
<p class="sheet-h">Sporten</p>
<div class="tiles">{% for kind, key, label, x in nav_items %}<a class="tile{% if key in hot_keys %} hot{% endif %}" href="{{ x[0][1] if kind == 'dd' else x }}"><span class="mi">{{ icons[key]|safe }}</span>{{ label }}{% if key in hot_keys %}<span class="tile-k">vandaag</span>{% endif %}</a>{% endfor %}{% for key, n, u in more_items if key not in shown_keys %}<a class="tile" href="{{ u }}"><span class="mi">{{ icons[key]|safe }}</span>{{ n }}</a>{% endfor %}</div>
<p class="sheet-h">Handig</p>
<div class="quick">{% for n, u in fighter_links[:1] %}<a class="hot" href="{{ u }}"><span class="promo-dot" aria-hidden="true"></span>{{ n }}</a>{% endfor %}{% for n, u in handig %}<a href="{{ u }}">{{ n }}</a>{% endfor %}</div>
</div></div></header>
<main id="main">
{{ body|safe }}
{% if author %}<section class="author-sec"><div class="wrap"><aside class="author" aria-label="Over de auteur">
<img src="{{ cfg.owner_photo }}" alt="{{ cfg.owner }}" width="88" height="88" loading="lazy">
<div><div class="author-k">Over de auteur</div>
<div class="author-n"><a href="/over/">{{ cfg.owner }}</a></div>
<p>{{ cfg.owner }} is SEO-specialist en de maker van hoelaatbegint.nl. Hij bepaalt welke bronnen we gebruiken en hoe tijden worden gecontroleerd. Aanvangstijden worden automatisch opgehaald bij de organisatoren en zenders, elke 15 minuten bijgewerkt en bij twee bronnen vergeleken.</p>
<p class="author-l"><a href="/over/">Zo werken we</a> · <a href="mailto:{{ cfg.contact_email }}?subject=Correctie">Fout gezien?</a></p></div>
</aside></div></section>{% endif %}
</main>
<footer class="site-foot"><div class="wrap">
<div class="foot-top">
<div class="foot-brand"><a class="brand" href="/">{{ logo|safe }}<span>hoelaat<b>begint</b><i>.nl</i></span></a>
<p>Elke aftrap, elke start. Altijd in Nederlandse tijd, elke 15 minuten automatisch gecontroleerd.</p>
{% if cfg.instagram_url %}<a class="foot-ig" href="{{ cfg.instagram_url }}" rel="noopener" target="_blank">{{ ig|safe }} Volg @hoelaatbegint</a>
<p class="foot-ig-k">Elke ochtend om 07:00 het sportprogramma van de dag.</p>{% endif %}</div>
<nav class="foot-cols" aria-label="Footer">
<div class="foot-col wide"><p class="foot-h">Sporten</p><ul class="foot-sports">{% for key, n, u in foot_sports %}<li><a href="{{ u }}"><span class="fi">{{ icons[key]|safe }}</span>{{ n }}</a></li>{% endfor %}</ul></div>
<div class="foot-col"><p class="foot-h">Voetbal</p><ul><li><a href="/eredivisie/">Eredivisie</a></li><li><a href="/knvb-beker/">KNVB Beker</a></li><li><a href="/ajax/">Ajax</a></li><li><a href="/feyenoord/">Feyenoord</a></li><li><a href="/psv/">PSV</a></li><li><a href="/az/">AZ</a></li><li><a href="/clubs/">Alle clubs</a></li></ul></div>
<div class="foot-col"><p class="foot-h">Op tv</p><ul><li><a href="/vandaag/">Sport op tv vandaag</a></li><li><a href="/espn-programma-vandaag/">ESPN</a></li><li><a href="/ziggo-sport-programma/">Ziggo Sport</a></li><li><a href="/viaplay-programma-vandaag/">Viaplay</a></li><li><a href="/nos-sport-vandaag/">NOS</a></li><li><a href="/kijken/">Alle kijkgidsen</a></li></ul></div>
<div class="foot-col"><p class="foot-h">Handig</p><ul>{% for n, u in fighter_links %}<li><a href="{{ u }}">Wanneer vecht {{ n }}?</a></li>{% endfor %}<li><a href="/sportkalender-2027/">Sportkalender 2027</a></li><li><a href="/formule-1/kalender/">F1 kalender 2027</a></li><li><a href="/formule-1/stand/">F1 stand</a></li><li><a href="/wk-darts/#nederlanders">Nederlanders op het WK darts</a></li><li><a href="/agenda/">Sport in je agenda</a></li></ul></div>
</nav></div>
<div class="legal"><span>© {{ year }} hoelaatbegint.nl · Tijden onder voorbehoud van wijzigingen door organisatoren en zenders.</span>
<span class="legal-links"><a href="/over/">Over ons &amp; werkwijze</a><a href="/privacy/">Privacy</a><a href="mailto:{{ cfg.contact_email }}?subject=Correctie">Fout gezien?</a></span>
<span class="legal-built">Bijgewerkt: {{ built }}</span></div>
</div></footer>
{% if cfg.instagram_url %}<div class="igp" id="igp" role="dialog" aria-label="Volg ons op Instagram" hidden><button class="igp-x" type="button" aria-label="Sluiten">×</button>
<div class="igp-row">{% if ig_post %}<img src="{{ ig_post }}" alt="" width="78" height="98" loading="lazy">{% endif %}<div><p class="igp-h">Niks meer <em>missen?</em></p><p>Elke ochtend om <b>07:00</b> het sportprogramma van de dag in je feed.</p></div></div>
<a class="igp-btn" href="{{ cfg.instagram_url }}" rel="noopener" target="_blank">{{ ig|safe }} Volg @hoelaatbegint</a></div>{% endif %}
<script src="/assets/app.js?v={{ version }}" defer></script>
</body></html>"""

MACROS = r"""
{% macro evrow(e, show_day=False) -%}
<li class="ev" {% if e.start %}data-start="{{ e.start }}" data-sport="{{ e.sport }}"{% else %}data-end-date="{{ e.end_day.isoformat() }}"{% endif %}>
  {% set si = sport_emoji.get(e.sport) %}{% if e.time %}<div class="t">{{ e.time }}{% if si %}<i class="si" aria-hidden="true">{{ si }}</i>{% endif %}</div>{% else %}<div class="t na">{% if e.is_range %}{{ e.day.day }}–{{ e.end_day.day }} {{ months[e.end_day.month-1][:3] }}{% else %}tijd<br>volgt{% endif %}{% if si %}<i class="si" aria-hidden="true">{{ si }}</i>{% endif %}</div>{% endif %}
  <div><div class="n"><a href="{{ e.url }}">{{ e.title }}</a></div>
  <div class="m">{% if show_day %}{{ e.day_label }} · {% endif %}{{ e.meta }}{% if e.time_note %} · {{ e.time_note }}{% endif %}</div></div>
  <div class="r"><span class="tag">{{ "Voetbal" if e.sport == "clubs" else e.sport_name }}</span>{% if e.start %}<span class="countdown"></span>{% endif %}</div>
</li>
{%- endmacro %}
{% macro schedule(events, show_day=False) -%}
{% set ns = namespace(day=None) %}
<ul class="events">
{% for e in events %}{% if not show_day and e.day_label != ns.day %}{% set ns.day = e.day_label %}</ul><div class="day">{{ e.day_label }}</div><ul class="events">{% endif %}{{ evrow(e, show_day) }}{% endfor %}
</ul>
{%- endmacro %}
{% macro answer(e, label) -%}
<div class="answer" data-start="{{ e.start }}" data-sport="{{ e.sport }}">
  <div><div class="label">{{ label }} <span class="badge">{{ "Voetbal" if e.sport == "clubs" else e.sport_name }}</span></div>
  <div class="what">{{ e.title }}</div>
  <div class="when">{{ e.day_label|capitalize }}{% if e.tv %} · live op <strong>{{ e.tv_detail }}</strong>{% endif %}</div></div>
  <div class="time">{{ e.time }}<small class="countdown"></small></div>
  <div class="actions">
    <a class="btn primary" href="/agenda/{{ e.id }}.ics" data-event="agenda">{{ cal|safe }} Zet in mijn agenda</a>
    <button class="btn" type="button" data-push="{{ e.sport }}">{{ bell|safe }} Melding 30 min vooraf</button>
    <a class="btn" href="#" data-share="{{ e.title }}: {{ e.day_label }} om {{ e.time }}{% if e.tv %} op {{ e.tv }}{% endif %}">{{ share|safe }} Deel</a>
  </div>
</div>
{%- endmacro %}
{% macro fightcard(e) -%}
{% if e.fightcard %}<section id="kaart"><div class="wrap"><h2>Volledige kaart: {{ e.title.split(':')[0] }}</h2>
{% for blk in e.fightcard %}<h3 class="fc-h">{{ blk.name }} <span>vanaf {{ blk.time }} · {{ blk.tv }}</span></h3>
<ol class="fc">{% for a, b, l in blk.bouts %}<li><b>{{ a }} – {{ b }}</b>{% if l %}<span>{{ l }}</span>{% endif %}</li>{% endfor %}</ol>{% endfor %}
<p class="note">{{ e.fightcard_note }} Gecontroleerd op {{ e.fightcard_checked }} bij {% for n, u in e.fightcard_sources %}<a href="{{ u }}" rel="nofollow noopener" target="_blank">{{ n }}</a>{% if not loop.last %}, {% endif %}{% endfor %}.</p>
</div></section>{% endif %}
{%- endmacro %}
{% macro opinion(e) -%}
{% if e.preview and "cite" not in e.preview and "<" not in e.preview %}<aside class="preview" aria-label="Voorbeschouwing">
<div class="preview-k">Voorbeschouwing</div>
<p>{{ e.preview }}</p>
<p class="preview-src">Samengesteld met AI uit: {% for u in e.preview_sources %}<a href="{{ u }}" rel="noopener nofollow" target="_blank">{{ u.split('/')[2].replace('www.', '') }}</a>{% if not loop.last %}, {% endif %}{% endfor %}</p>
</aside>{% endif %}
{% if e.take %}<aside class="preview take" aria-label="De kijk van Ronald">
<div class="preview-k">De kijk van Ronald</div>
<p>{{ e.take }}</p>
<p class="preview-src">Ingesproken door <a href="/over/">Ronald Voorbergen</a>, maker van hoelaatbegint.nl{% if e.take_date %}, {{ e.take_date }}{% endif %}. Een eigen mening, geen voorspelling met garantie.</p>
</aside>{% endif %}
{%- endmacro %}
{% macro faqblock(faq) -%}
<section id="faq"><div class="wrap"><h2>Veelgestelde vragen</h2>
{% for q, a in faq %}<details{% if loop.first %} open{% endif %}><summary>{{ q }}</summary><p>{{ a }}</p></details>{% endfor %}
</div></section>
{%- endmacro %}
"""

HOME = MACROS + r"""
<section class="hero"><div class="wrap">
<h1>Hoe laat begint het?</h1>
<p class="lede">Alle sport met Nederlanders, in Nederlandse tijd. Met zender, countdown en wat er gebeurt als ze doorgaan. Automatisch bijgewerkt, elke 15 minuten.</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
<div class="wrap">{{ answer(next, "Eerstvolgende met Nederlanders") }}{{ opinion(next) }}</div>
<section><div class="wrap"><h2>Sporten</h2>
<div class="grid sports">
{% for c in cards %}<a class="card sport-card{% if c.today %} today{% endif %}" href="{{ c.href }}"{% if c.evs %} data-evs="{{ c.evs }}"{% endif %}><div class="ico">{{ icons[c.key]|safe }}</div>{% if c.today %}<span class="sc-badge">Vandaag</span>{% endif %}<h3>{{ c.name }}</h3>{% if c.today %}<p class="next"><b>{{ c.time }}</b> <span class="sc-what">{{ c.what }}</span>{% if c.more %}<span class="sc-more">+{{ c.more }} meer vandaag</span>{% endif %}</p>{% else %}<p class="next">{{ c.next }}</p>{% endif %}</a>{% endfor %}
</div></div></section>
<section><div class="wrap"><h2>Binnenkort</h2>
{{ schedule(upcoming) }}
<p style="margin-top:18px"><a class="btn primary" href="/agenda/">{{ cal|safe }} Alles in je agenda</a></p>
</div></section>
"""

VANDAAG = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › Vandaag</div>
<h1>Sport op tv vandaag</h1>
<p class="lede">Alle sport met Nederlanders van <strong>{{ today_label }}</strong>, met aanvangstijd en zender.</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
<section><div class="wrap">
{% if tl %}<h2>Tv-gids van vandaag</h2>
<div class="tl" data-tl-start="{{ tl.start_iso }}" data-tl-span="{{ tl.span }}"><div class="tl-in">
<div class="tl-head"><div class="tl-ch">Zender</div><div class="tl-axis">{% for h in tl.hours %}<span style="left:{{ h.left }}%">{{ h.label }}</span>{% endfor %}</div></div>
{% for ch in tl.rows %}<div class="tl-row"><div class="tl-ch">{{ ch.name }}</div><div class="tl-track">{% for b in ch.blocks %}<a class="tl-b" href="{{ b.e.url }}" data-start="{{ b.e.start }}" data-sport="{{ b.e.sport }}" style="left:{{ b.left }}%;width:{{ b.width }}%" title="{{ b.e.time }} {{ b.e.title }}"><b>{{ b.e.time }}</b> {{ b.e.title }}</a>{% endfor %}</div></div>{% endfor %}
<div class="tl-now" hidden></div></div></div>
<p class="note">Oranje = begint als eerstvolgende. Tik op een blok voor countdown en agenda-knop.</p>
<h2 style="margin-top:32px">Alles van vandaag</h2>{% endif %}
{% if today %}{{ schedule(today, True) }}{% else %}<div class="card"><h3>Vandaag geen Nederlandse topsport</h3><p class="muted">Hieronder zie je wat er de komende dagen aankomt.</p></div>{% endif %}
<h2 style="margin-top:36px">De komende dagen</h2>
{{ schedule(soon) }}
</div></section>
"""

TOURNAMENT = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › {{ t.name }}</div>
<h1>{{ t.h1 }}</h1>
<p class="lede">{% if t.sport == "clubs" and next and t.slug != "clubs" %}{{ t.name }} speelt <strong>{{ next.day_label }} om {{ next.time }}</strong>: {{ next.title }}{% if next.tv %}, live op <strong>{{ next.tv_detail }}</strong>{% endif %}. Hieronder het hele programma, in Nederlandse tijd.{% elif t.fighter and next %}{{ t.fighter }} vecht weer op <strong>{{ next.day_label }}{% if next.time %} om {{ next.time }}{% endif %}</strong>: {{ next.title }}{% if next.tv %}, live op <strong>{{ next.tv_detail }}</strong>{% endif %}.{% if not next.time %} De precieze aanvangstijd volgt; zodra die bekend is, staat hij hier.{% endif %}{% else %}{{ t.answer|safe }}{% endif %}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
{% if next %}<div class="wrap">{{ answer(next, "Eerstvolgende") }}{{ opinion(next) }}</div>{% endif %}
<section><div class="wrap two">
<div class="prose"><h2>In het kort</h2><p>{{ t.intro }}</p></div>
<table class="facts">{% for k, v in t.facts %}<tr><th>{{ k }}</th><td>{{ v }}</td></tr>{% endfor %}</table>
</div></section>
<section><div class="wrap"><h2>Schema</h2>
<p class="note">Alle tijden in Nederlandse tijd.</p>
{% if events %}{{ schedule(events) }}{% elif t.fighter %}<div class="card"><h3>Nog geen gevecht gepland</h3><p class="muted">Zodra er een nieuw gevecht van {{ t.fighter }} is aangekondigd, staat het hier met datum, tijd en zender. Abonneer op het schema, dan komt het vanzelf in je agenda.</p></div>{% else %}<div class="card"><h3>Het programma wordt automatisch geladen</h3><p class="muted">Zodra de eerstvolgende wedstrijden zijn opgehaald, staan ze hier met tijd en zender.</p></div>{% endif %}
{% if t.clubs %}<div class="grid sports" style="margin-top:16px">{% for n, s in t.clubs %}<a class="card sport-card" href="/{{ s }}/"><div class="ico">{{ icons['clubs']|safe }}</div><h3>{{ n }}</h3><p class="next">Programma en zender</p></a>{% endfor %}</div>{% endif %}
<p style="margin-top:16px"><a class="btn primary" href="/agenda/{{ t.slug }}.ics" data-event="agenda">{{ cal|safe }} Abonneer op dit schema</a></p>
</div></section>
{% for fe in events if fe.fightcard %}{{ fightcard(fe) }}{% endfor %}
{% if t.scenario %}<section><div class="wrap"><h2>{{ t.scenario_title }}</h2>
<ol class="scenario">{% for a, b in t.scenario %}<li><b>{{ a }}</b>{{ b }}</li>{% endfor %}</ol>
<p class="note">{{ t.scenario_note }}</p></div></section>{% endif %}
{% if t.players %}<section id="nederlanders"><div class="wrap"><h2>{{ t.players_title }}</h2>
<div class="players">{% for p, how in t.players %}{% set d = (t.draw or {}).get(p) %}<a href="/darts/{{ slug(p) }}/"><b>{{ p }}{% if d and d.seed %} ({{ d.seed }}){% endif %}</b><span>{% if pstatus and pstatus.get(p) %}{{ pstatus[p] }}{% elif d %}tegen {{ d.opp }}{% else %}{{ how }}{% endif %}</span></a>{% endfor %}</div>
<p class="note">{{ t.players_note }}</p></div></section>{% endif %}
{% if related %}<section><div class="wrap"><h2>Ook handig</h2><p>{% for n, u in related %}<a class="btn" href="{{ u }}" style="margin:0 8px 8px 0">{{ n }}</a>{% endfor %}</p></div></section>{% endif %}
{{ faqblock(t.faq) }}
<section><div class="wrap sources"><h2>Bronnen</h2><ul>{% for n, u in t.sources %}<li><a href="{{ u }}" rel="nofollow noopener" target="_blank">{{ n }}</a></li>{% endfor %}</ul></div></section>
"""

PLAYER = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="/wk-darts/">WK darts</a> › {{ p }}</div>
<h1>Hoe laat speelt {{ p }}?</h1>
<p class="lede">{% if out %}{{ p }} is <strong>uitgeschakeld</strong> op het WK darts: hij verloor {% if out.round %}{{ out.round|inronde }} {% endif %}van {{ out.opp }} met <strong>{{ out.result }}</strong>.{% elif played and not mine %}{{ p }} won {% if played[-1].round %}{{ played[-1].round|inronde }} {% endif %}van {{ played[-1].opp }} met <strong>{{ played[-1].result }}</strong>. Wanneer hij zijn volgende wedstrijd speelt, staat hier zodra de PDC het bekendmaakt.{% elif mine %}{% if played %}{{ p }} won van {{ played[-1].opp }} ({{ played[-1].result }}). {% endif %}{{ p }} speelt zijn volgende WK-wedstrijd op <strong>{{ mine[0].day_label }}{% if mine[0].time %} om {{ mine[0].time }}{% endif %}</strong>.{% elif d %}{{ p }} speelt in de eerste ronde van het WK darts tegen <strong>{{ d.opp }}</strong>{% if d.r2 %}; bij winst wacht in ronde 2 {{ d.r2 }}{% endif %}. Op welke dag en hoe laat, maakt de PDC binnenkort bekend in het speelschema per sessie; dan staat het hier meteen, met countdown. Ronde 1 wordt gespeeld van 11 tot en met 19 december.{% else %}{{ p }} staat op de deelnemerslijst van het <strong>WK darts 2027</strong> (11 december – 3 januari, Alexandra Palace). Tegen wie en hoe laat hij zijn eerste wedstrijd speelt, wordt bepaald bij de <strong>loting op maandag 30 november</strong>; daarna staat het hier automatisch.{% endif %}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
{% if mine %}<div class="wrap">{% if mine[0].start %}{{ answer(mine[0], "Volgende wedstrijd") }}{% endif %}</div>{% endif %}
{% if played %}<section id="uitslagen"><div class="wrap"><h2>Uitslagen van {{ p }} op het WK</h2>
<table class="facts results">{% for e in played %}<tr><th>{{ e.round or "WK" }} · {{ e.day_label }}</th><td>{{ "Gewonnen" if e.won else "Verloren" }} van {{ e.opp }}: <strong>{{ e.result }}</strong></td></tr>{% endfor %}</table></div></section>{% endif %}
<section><div class="wrap two">
<div class="prose"><h2>{{ p }} op het WK</h2>
<p>{{ p }} plaatste zich via de {{ how }}. Alle 128 spelers beginnen in ronde 1, die loopt van vrijdag 11 tot en met zaterdag 19 december. Er zijn middagsessies vanaf 13:30 en avondsessies vanaf 20:00 Nederlandse tijd. Je kijkt live op Viaplay.</p></div>
<table class="facts"><tr><th>Toernooi</th><td><a href="/wk-darts/">WK darts 2027</a></td></tr><tr><th>Gekwalificeerd via</th><td>{{ how }}</td></tr>{% if d %}<tr><th>Tegenstander ronde 1</th><td>{{ d.opp }}</td></tr>{% if d.seed %}<tr><th>Geplaatst als</th><td>nummer {{ d.seed }}</td></tr>{% endif %}{% endif %}<tr><th>Ronde 1</th><td>11 t/m 19 december</td></tr><tr><th>Op tv</th><td>Viaplay</td></tr></table>
</div></section>
<section><div class="wrap"><h2>Wanneer speelt {{ p.split(' ')[0] }} als hij doorgaat?</h2>
<ol class="scenario">{% for a, b in t.scenario %}<li><b>{{ a }}</b>{{ b }}</li>{% endfor %}</ol>
<p class="note">{{ t.scenario_note }}</p></div></section>
<section><div class="wrap"><h2>Andere Nederlanders op het WK</h2>
<div class="players">{% for q, h in t.players if q != p %}<a href="/darts/{{ slug(q) }}/"><b>{{ q }}</b><span>{{ h }}</span></a>{% endfor %}</div></div></section>
{{ faqblock(faq) }}
"""

MATCH = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="/{{ t.slug }}/">{{ t.name }}</a> › {{ e.title }}</div>
<h1>{{ e.h1 or "Hoe laat begint " ~ e.title ~ "?" }}</h1>
{% if e.result and e.sport == "darts" %}<p class="lede">Uitslag: <strong>{{ e.title }} {{ e.result }}</strong>{% if e.winner %}. {{ e.winner }} wint{% endif %}. De wedstrijd werd gespeeld op {{ e.day_label }}.</p>{% elif e.result and e.sport in ("boksen", "glory", "ufc") %}<p class="lede">Uitslag: <strong>{{ e.result }}</strong>. Gevochten op {{ e.day_label }} rond {{ e.time }} Nederlandse tijd{% if e.city %} in {{ e.city }}{% endif %}.</p>{% else %}
<p class="lede">{{ e.title }} begint <strong>{{ e.day_label }} om {{ e.time }}</strong> Nederlandse tijd{% if e.city %} in {{ e.city }}{% endif %}.{% if e.tv %} Je kijkt live op <strong>{{ e.tv_detail }}</strong>.{% endif %}</p>{% endif %}
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
<div class="wrap">{{ answer(e, e.round or "Wedstrijd") }}{{ opinion(e) }}</div>
<section><div class="wrap two">
<div class="prose"><h2>Wat je moet weten</h2><p>{{ e.ai_intro or e.note or t.intro }}</p>
{% if e.tv %}<p><a class="btn" href="{{ tvlink }}" rel="nofollow sponsored noopener" target="_blank" data-event="zender">Kijk live op {{ e.tv }}</a></p>{% if aff %}<p class="aff">Via deze link verdienen we mogelijk een kleine vergoeding.</p>{% endif %}{% endif %}</div>
<table class="facts">
<tr><th>Datum</th><td>{{ e.day_label|capitalize }} {{ e.day.year }}</td></tr>
<tr><th>Aanvang</th><td>{{ e.time }} (Nederlandse tijd)</td></tr>{% if e.end_label %}<tr><th>Afgelopen rond</th><td>±{{ e.end_label }} (schatting, incl. rust)</td></tr>{% endif %}
{% if e.round %}<tr><th>Ronde</th><td>{{ e.round }}</td></tr>{% endif %}
{% if e.city %}<tr><th>Plaats</th><td>{{ e.venue ~ ', ' if e.venue and e.venue != e.city else '' }}{{ e.city }}</td></tr>{% endif %}
{% if e.tv %}<tr><th>Op tv</th><td>{{ e.tv_detail }}</td></tr>{% endif %}
<tr><th>Bron</th><td><a href="{{ e.source }}" rel="nofollow noopener" target="_blank">Bekijk bron</a></td></tr>
</table></div></section>
{% if e.amateur %}<section id="amateurs"><div class="wrap"><h2>Amateurs in de KNVB Beker</h2>
<p>{% if e.amateur|length == 2 %}{{ e.amateur[0] }} en {{ e.amateur[1] }} zijn allebei amateurclubs: een van de twee staat na vanavond in de volgende ronde van de beker.{% else %}{{ e.amateur[0] }} is een amateurclub en neemt het in de KNVB Beker op tegen een profclub. Voor de club, de spelers en het dorp of de wijk is dit de wedstrijd van het seizoen.{% endif %} Sinds 1954 haalden pas drie amateurclubs de halve finale: IJsselmeervogels (1975), VVSB (2016) en SV Spakenburg (2023).</p>
{% if amateur_games %}<h3>Alle amateurclubs in deze ronde</h3>{{ schedule(amateur_games) }}{% endif %}</div></section>{% endif %}
{{ fightcard(e) }}
{% if watch %}<section id="kijken"><div class="wrap"><h2>Zo kijk je {{ e.title }}</h2>
<div class="watch {{ 'free' if watch.free else 'paid' }}"><span class="watch-badge">{{ "Gratis" if watch.free else watch.label }}</span>
<p>{{ watch.text }}</p>
<p class="watch-src">Zenderinformatie gecontroleerd op {{ watch.checked_label }}{% if watch.official %} · <a href="{{ watch.official }}" rel="nofollow noopener" target="_blank">Officiële informatie van {{ watch.name }}</a>{% endif %}{% if zpage %} · <a href="{{ zpage }}">Alles op {{ watch.name }}</a>{% endif %}</p></div>
</div></section>{% endif %}
{% if t.scenario %}<section><div class="wrap"><h2>{{ t.scenario_title }}</h2>
<ol class="scenario">{% for a, b in t.scenario %}<li><b>{{ a }}</b>{{ b }}</li>{% endfor %}</ol></div></section>{% endif %}
<section><div class="wrap"><h2>Meer van {{ t.name }}</h2>{{ schedule(more) }}</div></section>
{{ faqblock(faq) }}
"""

KIJK = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="/vandaag/">Sport op tv</a> › {{ g.h1 }}</div>
<h1>{{ g.h1 }}</h1>
<p class="lede">{{ g.answer|safe }}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Kijkinformatie gecontroleerd op {{ checked }}</span></div>
</div></section>
{% if nx %}<div class="wrap">{{ answer(nx, "Eerstvolgende uitzending") }}</div>{% endif %}
<section><div class="wrap">
<h2>Waar kun je kijken?</h2>
<table class="facts rights"><tr><th>Optie</th><td><b>Gratis?</b></td></tr>{% for n, how, free in g.options %}<tr><th>{{ n }}<br><span class="muted" style="font-weight:400">{{ how }}</span></th><td class="{{ {'Gratis':'yes','Betaald':'no','Nee':'no'}.get(free, 'part') }}">{{ free }}</td></tr>{% endfor %}</table>
{% for h, txt in g.sections %}<h2 style="margin-top:32px">{{ h }}</h2><div class="prose"><p>{{ txt }}</p></div>{% endfor %}
<h2 style="margin-top:32px">De komende uitzendingen</h2><p class="note">Alle tijden in Nederlandse tijd, met per uitzending de zender.</p>
{% if list %}{{ schedule(list, True) }}{% else %}<div class="card"><h3>Even niets gepland</h3><p class="muted">Zodra er nieuwe tijden bekend zijn, staan ze hier.</p></div>{% endif %}
<p class="note" style="margin-top:18px">Bronnen: {% for n, u in g.sources %}<a href="{{ u }}" rel="nofollow noopener" target="_blank">{{ n }}</a>{% if not loop.last %} · {% endif %}{% endfor %}.</p>
<p style="margin-top:20px">{% for n, u in g.related %}<a class="btn" href="{{ u }}" style="margin:0 8px 8px 0">{{ n }}</a>{% endfor %}</p>
</div></section>
{{ faqblock(g.faq) }}
"""

KALENDER = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › Sportkalender {{ year }}</div>
<h1>Sportkalender {{ year }}</h1>
<p class="lede">Alle grote sportevenementen van {{ year }} met Nederlanders op één pagina{% if nxt %}. Het eerstvolgende: <strong>{{ nxt.title }}</strong>, {{ nxt.when }}{% if nxt.days > 0 %} (nog {{ nxt.days }} dagen){% endif %}{% endif %}. Klik door voor de exacte tijden en zenders zodra die bekend zijn.</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Data gecontroleerd op {{ checked }}</span></div>
</div></section>
<section><div class="wrap">
{% for month, items in months %}<h2 class="kal-m">{{ month }}</h2>
<div class="kal">{% for k in items %}<div class="kal-i{% if k.past %} past{% endif %}{% if k.now %} now{% endif %}">
<div class="kal-d"><b>{{ k.d1 }}</b>{% if k.d2 %}<span>t/m {{ k.d2 }}</span>{% endif %}</div>
<div class="kal-t"><span class="kal-s">{% if icons.get(k.sport) %}<span class="fi">{{ icons[k.sport]|safe }}</span>{% endif %}{{ k.sport_label }}</span>
<h3>{% if k.link %}<a href="{{ k.link }}">{{ k.title }}</a>{% else %}{{ k.title }}{% endif %}</h3>
<p class="muted">{{ k.where }}{% if k.note %} · {{ k.note }}{% endif %}</p></div>
<div class="kal-c">{% if k.now %}<span class="kal-live">Nu bezig</span>{% elif k.past %}Afgelopen{% else %}nog {{ k.days }} {{ 'dag' if k.days == 1 else 'dagen' }}{% endif %}</div>
</div>{% endfor %}</div>{% endfor %}
<p class="note" style="margin-top:24px">De data komen van de organisatoren en betrouwbare sportmedia; per evenement staat de bron in de broncode van deze pagina. Exacte aanvangstijden en zenders staan op onze pagina per sport zodra ze bekend zijn.</p>
</div></section>
{{ faqblock(faq) }}
"""

VIEW = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="{{ parent }}">{{ v.name }}</a> › {{ v.h1 }}</div>
<h1>{{ v.h1 }}</h1>
<p class="lede">{{ lede|safe }}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
{% if nx %}<div class="wrap">{{ answer(nx, label) }}{{ opinion(nx) }}</div>{% endif %}
<section><div class="wrap">
{% if v.mode == "kalender" %}<div class="prose"><p>{{ v.intro }}</p></div>
<h2>Alle races</h2><p class="note">Tijden in Nederlandse tijd. Staat er 'tijd volgt', dan is de starttijd nog niet bekendgemaakt.</p>{{ schedule(list, True) }}
{% elif v.mode == "vandaag" %}<h2>{{ today_label|capitalize }}</h2>
{% if list %}{{ schedule(list, True) }}{% else %}<div class="card"><h3>Vandaag geen {{ v.name }}</h3><p class="muted">Hieronder zie je wat er de komende dagen aankomt.</p></div>{% endif %}
<h2 style="margin-top:36px">De komende dagen</h2>{% if soon %}{{ schedule(soon) }}{% else %}<p class="muted">Nog niets gepland.</p>{% endif %}
{% else %}<h2>De komende uitzendingen</h2><p class="note">Alle tijden in Nederlandse tijd.</p>
{% if list %}{{ schedule(list) }}{% else %}<div class="card"><h3>Nog geen uitzendingen gepland</h3><p class="muted">Zodra er tijden bekend zijn, staan ze hier.</p></div>{% endif %}
{% if channels %}<h2 style="margin-top:36px">Op welke zender?</h2><table class="facts">{% for n, what in channels %}<tr><th>{{ n }}</th><td>{{ what }}</td></tr>{% endfor %}</table>{% endif %}
{% endif %}
{% if bc and bc.watch %}<h2 style="margin-top:36px">Zo kijk je {{ bc.name }}: gratis of betaald?</h2>
<table class="facts rights"><tr><th>Sport</th><td><b>Gratis?</b></td></tr>{% for what, how, free in bc.rights %}<tr><th>{{ what }}<br><span class="muted" style="font-weight:400">{{ how }}</span></th><td class="{{ {'ja':'yes','deels':'part','nee':'no'}[free] }}">{{ {'ja':'Gratis','deels':'Deels gratis','nee':'Betaald'}[free] }}</td></tr>{% endfor %}</table>
<div class="prose" style="margin-top:14px"><p>{{ bc.watch }}</p>
<p class="note">Zenderinformatie gecontroleerd op {{ bc_checked }} bij {% for u in bc.sources %}<a href="{{ u }}" rel="nofollow noopener" target="_blank">{{ u.split('/')[2].replace('www.', '') }}</a>{% if not loop.last %}, {% endif %}{% endfor %}. Officiële informatie: <a href="{{ bc.official }}" rel="nofollow noopener" target="_blank">{{ bc.name }}</a>.</p></div>{% endif %}
<p style="margin-top:20px">{% for n, u in related %}<a class="btn" href="{{ u }}" style="margin:0 8px 8px 0">{{ n }}</a>{% endfor %}</p>
</div></section>
{{ faqblock(faq) }}
"""

STAND = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="/formule-1/">Formule 1</a> › F1 stand</div>
<h1>F1 stand {{ st.season }}</h1>
<p class="lede">{{ lede|safe }}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Stand na race {{ st.round }} · bijgewerkt {{ fetched }}</span></div>
</div></section>
{% if nx %}<div class="wrap">{{ answer(nx, "Volgende sessie") }}</div>{% endif %}
<section><div class="wrap">
<h2>Coureurs</h2>
<div class="table-wrap"><table class="stand"><thead><tr><th scope="col">#</th><th scope="col">Coureur</th><th scope="col">Team</th><th scope="col" class="num">Zeges</th><th scope="col" class="num">Punten</th></tr></thead><tbody>
{% for r in st.drivers %}<tr{% if r.nationality == "Dutch" %} class="nl"{% endif %}><td>{{ r.pos }}</td><td>{{ r.name }}</td><td>{{ r.team }}</td><td class="num">{{ r.wins }}</td><td class="num"><b>{{ (r.points|int) if r.points == r.points|int else (r.points|string).replace(".", ",") }}</b></td></tr>{% endfor %}
</tbody></table></div>
<h2 style="margin-top:36px">Constructeurs</h2>
<div class="table-wrap"><table class="stand"><thead><tr><th scope="col">#</th><th scope="col">Team</th><th scope="col" class="num">Zeges</th><th scope="col" class="num">Punten</th></tr></thead><tbody>
{% for r in st.constructors %}<tr><td>{{ r.pos }}</td><td>{{ r.name }}</td><td class="num">{{ r.wins }}</td><td class="num"><b>{{ (r.points|int) if r.points == r.points|int else (r.points|string).replace(".", ",") }}</b></td></tr>{% endfor %}
</tbody></table></div>
<p class="note">Bron: <a href="https://www.formula1.com/en/results" rel="noopener" target="_blank">Formula 1</a> via de open Jolpica-database. Automatisch bijgewerkt na elke sessie.</p>
<p style="margin-top:20px"><a class="btn" href="/formule-1/" style="margin:0 8px 8px 0">Alle F1-tijden</a><a class="btn" href="/formule-1/kalender/" style="margin:0 8px 8px 0">F1 kalender 2027</a><a class="btn" href="/formule-1/vandaag/" style="margin:0 8px 8px 0">Formule 1 vandaag</a></p>
</div></section>
{{ faqblock(faq) }}
"""

RONDE = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › <a href="/eredivisie/">Eredivisie</a> › Speelronde {{ n }}</div>
<h1>Eredivisie speelronde {{ n }}</h1>
<p class="lede">{{ lede|safe }}</p>
<div class="byline"><img src="/assets/ronald-64.jpg" alt="" width="28" height="28"><span>Door <a href="/over/">{{ cfg.owner }}</a></span><span class="checked">Laatst gecontroleerd: {{ built }}</span></div>
</div></section>
<section><div class="wrap">
<h2>Programma</h2>{{ schedule(evs) }}
<p class="note">Alle wedstrijden zijn live te zien op ESPN. Staat er 'tijd volgt', dan heeft de KNVB de aanvangstijd nog niet vastgelegd.</p>
<p style="margin-top:20px">{% if prev %}<a class="btn" href="/eredivisie/speelronde-{{ prev }}/" style="margin:0 8px 8px 0">‹ Speelronde {{ prev }}</a>{% endif %}<a class="btn" href="/eredivisie/" style="margin:0 8px 8px 0">Hele Eredivisie-programma</a>{% if nxt %}<a class="btn" href="/eredivisie/speelronde-{{ nxt }}/" style="margin:0 8px 8px 0">Speelronde {{ nxt }} ›</a>{% endif %}</p>
</div></section>
{{ faqblock(faq) }}
"""

AGENDA = MACROS + r"""
<section class="hero"><div class="wrap">
<div class="crumbs"><a href="/">Home</a> › Agenda</div>
<h1>Sport in je eigen agenda</h1>
<p class="lede">Abonneer je één keer, en elke Nederlandse wedstrijd staat vanzelf in je agenda, met een herinnering 30 minuten vooraf. Wijzigt een tijd, dan past je agenda zich automatisch aan.</p>
</div></section>
<section><div class="wrap"><div class="grid sports">
<a class="card sport-card" href="webcal://{{ host }}/agenda/alles.ics" data-event="agenda"><div class="ico">{{ cal|safe }}</div><h3>Alles</h3><p class="next">Alle sporten met Nederlanders</p></a>
{% for key, s in sports.items() %}<a class="card sport-card" href="webcal://{{ host }}/agenda/{{ s.page }}.ics" data-event="agenda"><div class="ico">{{ icons[key]|safe }}</div><h3>{{ s.name }}</h3><p class="next">Abonneren</p></a>{% endfor %}
</div>
<div class="prose" style="margin-top:28px"><h2>Zo werkt het</h2>
<p><b>iPhone:</b> tik op een sport en kies <i>Abonneer</i>. <b>Android / Google Agenda:</b> kopieer de link (bijvoorbeeld <code>{{ base }}/agenda/alles.ics</code>) en kies in Google Agenda <i>Andere agenda's › Via URL</i>. <b>Outlook:</b> <i>Agenda toevoegen › Abonneren vanaf internet</i>.</p></div>
</div></section>
"""

PAGE = r"""
<section class="hero"><div class="wrap"><div class="crumbs"><a href="/">Home</a> › {{ h1 }}</div><h1>{{ h1 }}</h1></div></section>
<section><div class="wrap prose">{{ content|safe }}</div></section>
"""

OVER = """<p class="lead">Bij elke grote wedstrijd zoeken honderdduizenden Nederlanders hetzelfde: <b>hoe laat begint het, en waar kan ik het zien?</b> hoelaatbegint.nl geeft dat antwoord in één oogopslag. Voor alle sport met Nederlanders, altijd in Nederlandse tijd.</p>
<div class="about-stats"><div><b>{n_sports}</b><span>sporten en competities</span></div><div><b>{n_events}</b><span>wedstrijden en sessies in de planning</span></div><div><b>15 min</b><span>tussen twee controles</span></div><div><b>07:00</b><span>elke ochtend het programma op Instagram</span></div></div>
<h2>Wat je hier vindt</h2>
<ul><li><b>De aanvangstijd</b> van elke wedstrijd, race of sessie met Nederlanders, met een countdown.</li>
<li><b>De zender</b>: op welk kanaal of welke streamingdienst je het ziet.</li>
<li><b>Wat er gebeurt als ze doorgaan</b>: wanneer de volgende ronde dan is.</li>
<li><b>Een tv-gids van vandaag</b>, per zender op een tijdlijn.</li>
<li><b>Agenda-abonnementen</b> per sport of club, zodat elke wedstrijd vanzelf in je agenda staat.</li></ul>
<h2>Zo werkt het</h2>
<ol class="about-steps"><li><b>Verzamelen.</b> Elke 15 minuten halen we speelschema's op bij sportdatabronnen en officiële organisatoren.</li>
<li><b>Controleren.</b> Een nieuwe of gewijzigde tijd verschijnt pas als een officiële bron hem bevestigt. Spreken bronnen elkaar tegen, dan blijft de laatst bevestigde tijd staan en kijken we het na.</li>
<li><b>Publiceren.</b> Elke pagina laat zien wanneer hij voor het laatst is gecontroleerd en welke bron is gebruikt.</li></ol>
<p>Een voorbeeld: op 25 november 2026 stond Nederland – Tsjechië (EK handbal) bij een tv-aanbieder op donderdag 3 december. De officiële EHF-pagina zei vrijdag 4 december om 20:30. Wij tonen de officiële tijd.</p>
<h2>Welke sporten</h2>
<p>{sport_links}</p>
<h2>Hoe we AI gebruiken</h2>
<p>AI helpt ons officiële bronnen te doorzoeken en vat bij grote evenementen in een korte voorbeschouwing samen wat sportmedia schrijven over favorieten, parcours of stand. Onder elke voorbeschouwing staan de bronnen. Tijden, data en zenders komen altijd uit gecontroleerde bronnen, nooit uit een AI.</p>
<h2>Klopt er iets niet?</h2>
<p>Mail naar <a href="mailto:{email}?subject=Correctie">{email}</a>. We passen het zo snel mogelijk aan; de pagina toont daarna de nieuwe controletijd.</p>
<h2>Advertenties en links</h2>
<p>Bij sommige zenders gebruiken we een partnerlink. Neem je via zo'n link een abonnement, dan krijgen we mogelijk een kleine vergoeding. Dat heeft geen invloed op de informatie die we tonen. We maken geen reclame voor gokken en tonen geen odds.</p>
<h2>Wie zit erachter</h2>
<div class="about-who"><img src="{photo}" alt="{owner}" width="64" height="64" loading="lazy" onerror="this.style.display='none'"><p>hoelaatbegint.nl is een project van <b>{owner}</b>, SEO-specialist en sportliefhebber. Volg de site op <a href="{instagram}" rel="noopener" target="_blank">Instagram @hoelaatbegint</a> of mail naar <a href="mailto:{email}">{email}</a>.</p></div>"""

PRIVACY = """<p>hoelaatbegint.nl verzamelt zo weinig mogelijk gegevens.</p>
<h2>Bezoekstatistieken</h2><p>We meten bezoeken met Cloudflare Web Analytics. Dat gebeurt zonder cookies en zonder persoonsgegevens te bewaren. Daarom vragen we geen toestemming en tonen we geen cookiebanner.</p>
<h2>Pushmeldingen</h2><p>Als je meldingen aanzet, krijg je een anonieme abonnements-ID via OneSignal. Je kunt meldingen altijd uitzetten in je browser.</p>
<h2>Agenda-abonnementen</h2><p>Een agenda-abonnement is een openbaar bestand dat je agenda zelf ophaalt. We weten niet wie zich abonneert.</p>
<h2>Contact</h2><p>Een mail naar ons bewaren we maximaal 12 maanden. Vragen over privacy: <a href="mailto:{email}">{email}</a>.</p>
<h2>Verwerkers</h2><p>Cloudflare (hosting en statistieken), OneSignal (pushmeldingen).</p>"""


# ------------------------------------------------------------------ build
def main():
    now = datetime.fromisoformat(os.environ["BUILD_NOW"]) if os.environ.get("BUILD_NOW") else datetime.now(UTC)  # BUILD_NOW alleen om te testen
    events_raw = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))["events"]
    tournaments = json.loads((ROOT / "data" / "tournaments.json").read_text(encoding="utf-8"))
    broadcasters = json.loads((ROOT / "data" / "broadcasters.json").read_text(encoding="utf-8"))
    tournaments_known = json.loads((ROOT / "data" / "tournaments.json").read_text(encoding="utf-8"))
    # Vangnet: onbekende sport of pagina nooit de hele build laten breken
    events_raw = [e for e in events_raw if e.get("sport") in SPORTS]
    for e in events_raw:
        if e.get("tournament") not in tournaments_known:
            e["tournament"] = SPORTS[e["sport"]]["page"] if SPORTS[e["sport"]]["page"] in tournaments_known else next(iter(tournaments_known))
    for e in events_raw:  # gevechten aan de vechterspagina koppelen
        if e["sport"] in ("glory", "ufc", "boksen"):
            txt = slugify(e["title"] + " " + " ".join(e.get("participants", [])))
            e["clubs"] = sorted(set(e.get("clubs", [])) | {f for f in FIGHTERS if f in txt})
    CLUB_TOKENS = {"ajax": ("ajax",), "feyenoord": ("feyenoord",), "psv": ("psv",), "az": ("az",), "fc-utrecht": ("utrecht",), "fc-twente": ("twente",),
                  "sc-heerenveen": ("heerenveen",), "fc-groningen": ("groningen",), "nec": ("nec",), "go-ahead-eagles": ("eagles",),
                  "ado-den-haag": ("ado",), "sc-cambuur": ("cambuur",), "excelsior": ("excelsior",), "fortuna-sittard": ("fortuna",),
                  "pec-zwolle": ("pec",), "sparta-rotterdam": ("sparta",), "telstar": ("telstar",), "willem-ii": ("willem",)}
    for e in events_raw:  # clubwedstrijden aan de juiste clubpagina('s) koppelen
        if e["sport"] == "clubs":
            toks = set(slugify(e["title"] + " " + " ".join(e.get("participants", []))).split("-"))
            if "jong" in toks:  # Jong Ajax/Jong PSV e.d. horen niet op de clubpagina
                toks = set()
            hit = {c for c, ts in CLUB_TOKENS.items() if any(x in toks for x in ts)}
            if "excelsior" in hit and toks & {"31", "maassluis"}:  # amateurclubs Excelsior '31 / Maassluis zijn niet Excelsior Rotterdam
                hit.discard("excelsior")
            e["clubs"] = sorted(set(e.get("clubs", [])) | hit)
    events = sorted((prep(e, broadcasters, now) for e in events_raw), key=lambda e: (e["dt"], e["id"]))
    upcoming_all = [e for e in events if e["upcoming"]]
    upcoming = [e for e in upcoming_all if e["nl"]]  # home/vandaag: alleen sport met Nederlanders
    built = now.astimezone(NL)
    built_label = f"{d_label(built.date())}, {built.strftime('%H:%M')}"
    version = built.strftime("%Y%m%d%H%M")
    logo = (ROOT / "site" / "assets" / "logo.svg").read_text().replace('role="img" aria-label="hoelaatbegint.nl"', 'aria-hidden="true"')

    env = Environment(loader=BaseLoader(), autoescape=True)
    _daily = sorted((ROOT / "social" / "posts").glob("daily-*.jpg")) if (ROOT / "social" / "posts").exists() else []
    _thumb = (ROOT / "social" / "thumbs" / _daily[-1].name) if _daily else None
    env.globals["ig_post"] = (f"/social/thumbs/{_thumb.name}" if _thumb.exists() else f"/social/posts/{_daily[-1].name}") if _daily else ""  # nieuwste dagpost als voorbeeld in de Instagram-pop-up
    # Menu wisselt mee met de dag: sporten met iets belangrijks vandaag (of vannacht vóór 08:00) staan vooraan, met stip.
    # Sporten uit 'Meer' komen die dag los in het hoofdmenu. Volgorde op belang (zelfde idee als de Instagram-keuze).
    _today = now.astimezone(NL).date()
    NAV_KEY = {"leeuwinnen": "voetbal"}  # Leeuwinnen hangen onder Oranje

    def _w(e):
        w = 10
        if e["sport"] in ("voetbal", "leeuwinnen", "handbal"):
            w += 25
        if indexable(e):
            w += 30
        if e["sport"] == "clubs" and any(c in slugify(e["title"]).split("-") for c in ("ajax", "feyenoord", "psv", "az", "twente")):
            w += 20
        if e["sport"] in ("f1", "darts", "schaatsen", "glory", "boksen"):
            w += 15
        if e.get("tv"):
            w += 5
        return w
    _score = {}
    for e in events:
        if e.get("start") and e["end_dt"] >= now and (e["day"] == _today or (e["day"] == _today + timedelta(days=1) and e["local"].hour < 8)) \
                and (e["nl"] or e["sport"] in ("ufc", "glory", "boksen")):
            k = NAV_KEY.get(e["sport"], e["sport"])
            _score[k] = max(_score.get(k, 0), _w(e))
    # Sporten zonder iets binnen 21 dagen (bv. F1 buiten het seizoen, Oranje tussen interlands) naar 'Meer' (wens Ronald 10-12: menu niet te vol)
    _active = {NAV_KEY.get(e["sport"], e["sport"]) for e in events
               if e.get("start") and now <= e["end_dt"] and e["dt"] <= now + timedelta(days=21) and (e["nl"] or e["sport"] in ("ufc", "glory", "boksen"))}
    # Voetbal en Oranje blijven vast staan; alleen als er vechtsport 'binnenkort' in het menu komt, wijkt een Oranje zonder interland naar 'Meer'
    _fight_soon = {e["sport"] for e in events if e.get("start") and e["sport"] in ("glory", "ufc", "boksen") and indexable(e)
                   and now <= e["end_dt"] and e["dt"] <= now + timedelta(days=3)}
    _fixed = {"clubs"} | ({"voetbal"} if len(_fight_soon) < 3 else set())  # 3 vechtsporten tegelijk = te vol: dan wijkt Oranje (wens Ronald 10-12)
    _nav = [n for n in NAV if n[0] in _active or n[0] in _fixed]
    _more = MORE_NAV + [(k, label, subs[0][1]) for k, label, subs in NAV if not (k in _active or k in _fixed)]
    # Vechtsport uit 'Meer' staat 3 dagen vooraf al in het hoofdmenu (zonder stip), zodat bezoekers Glory/UFC/boksen vinden
    _soon = {}
    for e in sorted((e for e in events if e.get("start") and e["sport"] in ("glory", "ufc", "boksen") and indexable(e)
                     and now <= e["end_dt"] and e["dt"] <= now + timedelta(days=3)), key=lambda e: e["dt"]):
        _soon.setdefault(e["sport"], e)
    _items = [("dd", k, label, subs) for k, label, subs in _nav] + [("link", k, n, u) for k, n, u in _more if k in _score or k in _soon]
    if "boksen" in _score or "boksen" in _soon:  # boksen heeft geen eigen menu-item: link naar het gevecht zelf (of Rico)
        _bx = _soon.get("boksen")
        _items.append(("link", "boksen", "Rico Verhoeven", "/rico-verhoeven/") if not _bx or "rico-verhoeven" in _bx.get("clubs", [])
                      else ("link", "boksen", "Boksen", _bx["url"]))
    _base = {it[1]: i for i, it in enumerate(_items)}
    _items.sort(key=lambda it: (-_score.get(it[1], -1), _base[it[1]]))
    env.globals["sport_emoji"] = SPORT_EMOJI
    env.filters["inronde"] = lambda r: (f"in {r.lower()}" if (r or "").lower().startswith("ronde") else f"in de {(r or '').lower()}") if r else ""
    env.globals["nav_items"] = _items
    env.globals["hot_keys"] = [k for k in _score]
    env.globals["shown_keys"] = [k for k in _score] + [k for k in _soon]
    env.globals["more_items"] = _more
    # Vechterspagina's staan pas bij 'Handig' als er binnen 3 dagen een gevecht is (geen namen tussen de sporten)
    env.globals["fighter_links"] = [(n, f"/{f}/") for f, n in FIGHTERS.items()
                                    if any(f in e.get("clubs", []) and e["end_dt"] >= now and e["dt"] <= now + timedelta(days=3) for e in events)]
    # 'Handig' in het menu-scherm: bewust kort (max 5 + Instagram). Vast: tv vandaag, kalender, kijkgidsen; plus 1 seizoenslink.
    _m = now.astimezone(NL).date()
    _season = (("WK darts schema", "/wk-darts/") if (_m.month == 12 or (_m.month == 1 and _m.day <= 4))
               else ("F1 stand", "/formule-1/stand/") if 3 <= _m.month <= 11 else ("Schaatsprogramma", "/schaatsen/"))
    env.globals["handig"] = [("Sport op tv vandaag", "/vandaag/"), ("Waar kijk je sport?", "/kijken/"), ("Sportkalender 2027", "/sportkalender-2027/"), _season]
    env.globals["foot_sports"] = [("f1", "Formule 1", "/formule-1/"), ("clubs", "Voetbal", "/clubs/"), ("darts", "Darts", "/wk-darts/"),
                                  ("schaatsen", "Schaatsen", "/schaatsen/"), ("voetbal", "Oranje", "/nederlands-elftal/"), ("leeuwinnen", "Leeuwinnen", "/oranje-leeuwinnen/"),
                                  ("veldrijden", "Veldrijden", "/veldrijden/"), ("handbal", "Handbal", "/ek-handbal-vrouwen/"), ("hockey", "Hockey", "/hockey/"),
                                  ("glory", "Glory", "/glory/"), ("ufc", "UFC", "/ufc/")]
    env.globals.update(nav=NAV, more_nav=MORE_NAV, months=MONTHS, ig=IG_ICON, cal=CAL_ICON, bell=BELL_ICON, share=SHARE_ICON, slug=slugify,
                       icons=ICONS, sports=SPORTS, built=built_label, base=BASE, cfg=CONFIG)
    base_tpl = env.from_string(BASE_TPL)

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "site" / "assets", DIST / "assets")
    shutil.copy(ROOT / "site" / "assets" / "favicon.ico", DIST / "favicon.ico")  # Google vraagt /favicon.ico op (gaf 404)
    (DIST / "agenda").mkdir(parents=True)
    pages = []

    overrides_file = ROOT / "data" / "title_overrides.json"
    overrides = json.loads(overrides_file.read_text(encoding="utf-8")) if overrides_file.exists() else {}

    lastmod_file = ROOT / "data" / "lastmod.json"
    lastmods = json.loads(lastmod_file.read_text(encoding="utf-8")) if lastmod_file.exists() else {}
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    index_rounds = set()

    def write(path, title, description, body, og="default", active=None, jsonld=(), priority="0.7", index=True):
        index = index and not thin(path, body)
        if not (ROOT / "site" / "og" / f"{og}.png").exists():
            og = "default"
        title = overrides.get(path, {}).get("title", title)
        description = overrides.get(path, {}).get("description", description)
        if len(title) > 60 and title.endswith(" | hoelaatbegint.nl"):
            title = title[: -len(" | hoelaatbegint.nl")]  # merknaam weg als de titel anders wordt afgekapt
        # lastmod alleen bij echte inhoudswijziging (tijdstempels tellen niet mee)
        digest = hashlib.sha1((title + description + body.replace(built_label, "")).encode()).hexdigest()[:16]
        prev = lastmods.get(path)
        if not prev or prev[0] != digest:
            lastmods[path] = [digest, stamp]
        html = base_tpl.render(title=title, description=description, path=path, active_path=path, author=path not in ("/over/", "/privacy/", "/agenda/"), body=body, og=og, active=active,
                               jsonld=[json.dumps(x, ensure_ascii=False).replace("</", "<\\/") for x in list(jsonld) + [webpage(path, title)] if x], logo=logo,
                               version=version, year=built.year, index=index)
        out = DIST / path.strip("/") / "index.html" if path != "/" else DIST / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        pages.append((path, priority, index))

    def thin(path, body):
        """Kwaliteit boven aantal (4-12-2026): dunne of dubbele pagina's niet in de index (wel bruikbaar, follow)."""
        if path in THIN_NOINDEX:
            return True
        if path in EMPTY_NOINDEX and 'class="ev' not in body:
            return True  # geen enkel evenement gepland: pas indexeren als er iets te melden is
        m = re.match(r"/eredivisie/speelronde-(\d+)/$", path)
        if m and int(m.group(1)) not in index_rounds:
            return True  # alleen de lopende en de eerstvolgende speelronde
        return False

    def webpage(path, title):
        if path in ("/over/", "/privacy/", "/agenda/"):
            return None
        return {"@context": "https://schema.org", "@type": "WebPage", "url": BASE + path, "name": title.split(" | ")[0],
                "inLanguage": "nl-NL", "dateModified": lastmods.get(path, [None, stamp])[1],
                "author": {"@type": "Person", "name": CONFIG["owner"], "url": BASE + "/over/", "jobTitle": "SEO-specialist",
                           "image": BASE + CONFIG.get("owner_photo", ""),
                           "sameAs": [x for x in (CONFIG.get("owner_linkedin"), CONFIG["owner_url"]) if x]},
                "publisher": {"@type": "Organization", "name": "hoelaatbegint.nl", "url": BASE}}

    org = {"@context": "https://schema.org", "@type": "Organization", "name": "hoelaatbegint.nl", "url": BASE,
           "logo": BASE + "/assets/logo.svg", "sameAs": CONFIG.get("same_as", [])}

    def crumbs(*items):
        return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(items)]}

    def faq_ld(faq):
        return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}

    views = json.loads((ROOT / "data" / "pages.json").read_text(encoding="utf-8"))["views"]
    timed_nl = [e for e in upcoming if e.get("start") and e["nl"] and e["dt"] > now]

    # --- home
    nexts = {}
    for key in SPORTS:
        nx = next((e for e in upcoming if e["sport"] == key), None)
        nexts[key] = (f"{nx['day_label']}{', ' + nx['time'] if nx['time'] else ''}" if nx else "Binnenkort")
    # Sportkaarten: wat vandaag nog komt staat vooraan met badge, tijd en eerste wedstrijd
    cards, today_nl = [], now.astimezone(NL).date()
    hot_order = env.globals.get("hot_keys", [])
    for key, sp in SPORTS.items():
        if key == "boksen" and not any(e["sport"] == "boksen" for e in upcoming):
            continue  # Rico alleen als er een gevecht gepland is
        # vandaag, plus wat vannacht vóór 06:00 begint (bv. een boksgala om 02:00) telt ook als 'vandaag'
        _night = datetime.combine(today_nl + timedelta(days=1), datetime.min.time(), NL).replace(hour=6)
        tod = [e for e in upcoming if e["sport"] == key and e.get("start") and e["end_dt"] >= now
               and (e["day"] == today_nl or (e["day"] == today_nl + timedelta(days=1) and e["dt"] < _night))]
        name = {"clubs": "Voetbal", "voetbal": "Oranje"}.get(key, sp["name"])
        nx = next((e for e in upcoming if e["sport"] == key), None)
        c = {"key": key, "page": sp["page"], "name": name, "next": nexts[key], "today": bool(tod),
             "next_dt": nx["dt"] if nx else None,
             "href": nx["url"] if key == "boksen" and nx and "rico-verhoeven" not in nx.get("clubs", []) else f"/{sp['page']}/"}
        if tod:
            f = tod[0]
            c.update(time=("vannacht " if f["day"] != today_nl else "") + f["time"], what=f["title"].replace(" (vrouwen)", ""), more=len(tod) - 1)
            # voor app.js: kaart knippert 'Live' zolang er iets bezig is (wens Ronald 11-12)
            c["evs"] = json.dumps([{"s": e["dt"].isoformat(), "e": e["end_dt"].isoformat(), "t": ("vannacht " if e["day"] != today_nl else "") + e["time"],
                                    "w": e["title"].replace(" (vrouwen)", "")} for e in tod], ensure_ascii=False)
        cards.append(c)
    _far = now + timedelta(days=3650)
    cards.sort(key=lambda c: (not c["today"], c["key"] not in ("voetbal", "leeuwinnen", "handbal") if c["today"] else 0,
                              c["next_dt"] or _far))  # vandaag: Oranje eerst, dan op tijd; rest: wat het eerst komt (wens Ronald 11-12)
    body = env.from_string(HOME).render(next=timed_nl[0], upcoming=upcoming[:14], nexts=nexts, cards=cards)
    write("/", "Hoe laat begint het? Sport met Nederlanders in Nederlandse tijd | hoelaatbegint.nl",
          "Hoe laat speelt Nederland? Aanvangstijden, zender en countdown voor darts, schaatsen, Oranje, handbal, F1, veldrijden en hockey. Elke 15 minuten bijgewerkt.",
          body, jsonld=[org, {"@context": "https://schema.org", "@type": "WebSite", "name": "hoelaatbegint.nl", "url": BASE + "/",
                       "inLanguage": "nl-NL", "description": "Aanvangstijden van sport met Nederlanders, in Nederlandse tijd, met zender."}], priority="1.0")

    # --- vandaag
    today = built.date()
    todays = [e for e in upcoming if e["day"] <= today <= e["end_day"]]
    soon = [e for e in upcoming if e["day"] > today][:10]
    body = env.from_string(VANDAAG).render(today=todays, soon=soon, today_label=d_label(today), tl=timeline(todays, today))
    write("/vandaag/", f"Sport op tv vandaag ({d_label(today)}) | hoelaatbegint.nl",
          f"Welke sport is er vandaag op tv? Alle wedstrijden met Nederlanders van {d_label(today)}, met aanvangstijd en zender.",
          body, jsonld=[crumbs(("Home", "/"), ("Vandaag", "/vandaag/"))], priority="0.9")

    # --- toernooien
    ronde_links = [n for n, evs in eredivisie_rounds(events).items() if round_live(evs, now)][:3]
    for slug, t in tournaments.items():
        if slug == "clubs":
            tev = [e for e in events if e["sport"] == "clubs" and e["nl"]]
        elif slug == "ek-2028":
            tev = [e for e in events if e["tournament"] == slug or ("EK" in e["title"] and "2028" in e["title"])]
        elif slug == "eredivisie":
            tev = [e for e in events if e["sport"] == "clubs" and "eredivisie" in (e.get("round") or "").lower()]
        else:
            tev = [e for e in events if e["tournament"] == slug or slug in e.get("clubs", [])]
        tup = [e for e in tev if e["upcoming"]] or tev
        nx = next((e for e in tup if e.get("start") and e["dt"] > now and (e["nl"] or t.get("sport") in ("clubs", "ufc", "glory", "boksen"))), None)
        related = [(x["h1"], x["path"]) for x in views if x.get("club") == slug or (not x.get("club") and t.get("sport") in x.get("sports", []) and slug != "clubs")]
        related += [tuple(x) for x in t.get("related", [])]
        if slug == "eredivisie":
            related = [(f"Speelronde {n}", f"/eredivisie/speelronde-{n}/") for n in ronde_links] + related
        pstatus = {}
        for p, _h in t.get("players", []):
            pl = sorted([e for e in tev if e.get("result") and (p in e.get("participants", []) or p in e["title"])], key=lambda e: e["dt"])
            if pl:
                o = next((x.strip() for x in pl[-1]["title"].split("–") if x.strip() != p), "")
                pstatus[p] = (f"won van {o} ({pl[-1]['result']})" if (pl[-1].get("winner") or "").strip() == p else f"uitgeschakeld door {o} ({pl[-1]['result']})")
        body = env.from_string(TOURNAMENT).render(t=t, events=tup, next=nx, related=related, pstatus=pstatus)
        lds = [crumbs(("Home", "/"), (t["name"], f"/{slug}/")), faq_ld(t["faq"])] + [jsonld_event(e) for e in tup if e.get("start")]
        write(f"/{slug}/", f"{t['title']} | hoelaatbegint.nl", t["description"], body, og=slug,
              active=slug, jsonld=lds, priority="0.9")
        (DIST / "agenda" / f"{slug}.ics").write_text(ics(tev, f"{t['name']} · hoelaatbegint.nl"), encoding="utf-8")

        # spelerspagina's
        for p, how in t.get("players", []):
            _his = [e for e in tev if p in e.get("participants", []) or p in e["title"]]
            played = sorted([e for e in _his if e.get("result")], key=lambda e: e["dt"])
            for e in played:
                e["opp"] = next((x.strip() for x in e["title"].split("–") if x.strip() != p), "")
                e["won"] = (e.get("winner") or "").strip() == p
            out = next((e for e in played if e.get("winner") and not e["won"]), None)
            mine = [] if out else [e for e in _his if e["upcoming"] and not e.get("result")]
            d = (t.get("draw") or {}).get(p)
            res_faq = [[f"Heeft {p} gewonnen op het WK darts?", (f"Nee. {p} verloor {env.filters['inronde'](out.get('round')) or 'op het WK'} van {out['opp']} ({out['result']}) en is uitgeschakeld." if out else
                         f"Ja. {p} won zijn laatste WK-wedstrijd van {played[-1]['opp']} met {played[-1]['result']}.")]] if played else []
            faq = res_faq + ([] if out else [[f"Tegen wie speelt {p} op het WK darts?", f"In de eerste ronde tegen {d['opp']}." + (f" Bij winst wacht in ronde 2 {d['r2']}." if d.get("r2") else "")]] if d else []) + [
                   [f"Hoe laat speelt {p} op het WK darts?", (f"{p} speelt {mine[0]['day_label']}" + (f" om {mine[0]['time']}" if mine[0].get("time") else "") + ".") if mine else
                    (f"{p} is uitgeschakeld en speelt niet meer op dit WK." if out else "De PDC maakt het speelschema per sessie kort na de loting bekend. Zodra dat er is, staat de exacte dag en tijd op deze pagina.")],
                   [f"Waar kan ik {p} live zien?", "Het WK darts is in Nederland live te zien op Viaplay."],
                   [f"Wanneer is de finale?", "Zondag 3 januari 2027 om 21:00 Nederlandse tijd."]]
            body = env.from_string(PLAYER).render(p=p, how=how, t=t, mine=mine, faq=faq, d=d, played=played, out=out)
            write(f"/darts/{slugify(p)}/", f"Hoe laat speelt {p} op het WK darts 2027? | hoelaatbegint.nl",
                  f"Wanneer en hoe laat speelt {p} op het WK darts 2027? Datum, tijd, tegenstander, zender en wanneer hij speelt als hij doorgaat.",
                  body, og=slug, active=slug,
                  jsonld=[crumbs(("Home", "/"), ("WK darts", "/wk-darts/"), (p, f"/darts/{slugify(p)}/")), faq_ld(faq)], priority="0.6")

    # --- wedstrijdpagina's (kleine duels: noindex; 3 dagen na afloop: 301 naar de sport-/clubpagina)
    redirects = [
        # oude URL van de Glory-avond (voor de naam van het hoofdgevecht erbij kwam); Google crawlde hem nog
        "/wedstrijd/glory-collision-10/ /wedstrijd/glory-collision-10-kromah-plazibat-2026-12-12/ 301",
        # tegenstander stond als "nummer 2 poule E" tot 15-12 (Polen); oude URL was al live
        "/wedstrijd/nederland-nummer-2-poule-e-vrouwen-2026-12-15/ /wedstrijd/nederland-polen-vrouwen-2026-12-15/ 301",
        # dubbele AI-versie met omgedraaide thuisploeg (28-12); het echte duel staat op viking-psv
        "/wedstrijd/psv-viking-fk-2027-01-20/ /wedstrijd/viking-psv-2027-01-20/ 301",
    ]
    for e in events:
        if e.get("page") and not e.get("start") and e.get("tournament") in tournaments:
            redirects.append(f"/wedstrijd/{e['page']}/ /{tournaments[e['tournament']]['slug']}/ 302")  # tijdelijk: pagina komt zodra de tijd bekend is
        if not (e.get("page") and e.get("start")):
            continue
        t = tournaments[e["tournament"]]
        if e["end_dt"] < now - timedelta(days=3):
            if e["end_dt"] > now - timedelta(days=400):
                redirects.append(f"{e['url']} /{t['slug']}/ 301")
            continue
        more = [x for x in events if x["tournament"] == e["tournament"] and x["id"] != e["id"] and x["upcoming"]][:6]
        b = broadcasters.get(e.get("broadcaster", ""), {})
        same_t = [x for x in events if x["tournament"] == e["tournament"] and x["id"] != e["id"] and x.get("start")]
        faq = match_faq(e, b, same_t, t["name"])
        watch = watch_info(e, b)
        if watch and watch.get("checked"):
            _c = date.fromisoformat(watch["checked"]); watch["checked_label"] = f"{_c.day} {MONTHS[_c.month - 1]} {_c.year}"
        zpage = {"espn": "/espn-programma-vandaag/", "ziggo": "/ziggo-sport-programma/", "viaplay": "/viaplay-programma-vandaag/", "nos": "/nos-sport-vandaag/"}.get(e.get("broadcaster"))
        # Ver vooruit zoeken mensen op "wanneer"/"datum" (GSC 2-12: "nederland portugal wanneer/datum", 0 kliks op 'Hoe laat begint')
        _far = (e["day"] - now.date()).days > 21 and not e.get("seo_title") and e["sport"] != "clubs"
        _title = (f"Wanneer is {e['title']}? {e['day_label']} {e['day'].year}, {e['time']}" if _far else
                  e.get("seo_title") or f"{e.get('h1') or 'Hoe laat begint ' + e['title'] + '?'} {short_day(e['day'])}, {e['time']} | hoelaatbegint.nl")
        if _far:
            faq.insert(0, [f"Wanneer is {e['title']}?", f"{e['title']} is op {e['day_label']} {e['day'].year}. De wedstrijd begint om {e['time']} Nederlandse tijd."])
        amateur_games = [x for x in events if x.get("amateur") and x["id"] != e["id"] and x["upcoming"]] if e.get("amateur") else []
        body = env.from_string(MATCH).render(e=e, t=t, more=more, faq=faq, watch=watch, zpage=zpage, amateur_games=amateur_games, tvlink=b.get("affiliate_url") or b.get("url", "#"), aff=bool(b.get("affiliate_url")))
        write(e["url"], _title,
              (f"Datum: {e['day_label']} {e['day'].year}. " if _far else "") + f"{e['title']} begint {e['day_label']} om {e['time']} Nederlandse tijd{', live op ' + e['tv_detail'] if e.get('tv') else ''}. Met countdown en agenda-knop.",
              body, og=e["tournament"], active=e["tournament"],
              jsonld=[jsonld_event(e), crumbs(("Home", "/"), (t["name"], f"/{t['slug']}/"), (e["title"], e["url"])), faq_ld(faq)], priority="0.8",
              index=indexable(e))

    # --- Eredivisie per speelronde: /eredivisie/speelronde-N/ (lopende + komende rondes; oud: 301 naar /eredivisie/)
    rounds = eredivisie_rounds(events)
    live_rounds = [n for n, evs in rounds.items() if round_live(evs, now)]
    index_rounds.update(sorted(live_rounds)[:2])
    for n, evs in rounds.items():
        path = f"/eredivisie/speelronde-{n}/"
        if n not in live_rounds:
            redirects.append(f"{path} /eredivisie/ 301")
            continue
        days = []
        for e in evs:
            if not days or days[-1][0] != e["day_label"]:
                days.append((e["day_label"], []))
            days[-1][1].append(e)
        first, last = evs[0]["day"], evs[-1]["day"]
        span = range_label(first, last) if first != last else d_label(first)
        timed = [e for e in evs if e.get("start")]
        top = next((e for e in evs if e.get("h1") and "Klassieker" in e["h1"]), None) or next((e for e in evs if e.get("clubs") and len(e["clubs"]) >= 2), None)
        lede = (f"Speelronde {n} van de Eredivisie wordt gespeeld van <strong>{span}</strong>: {len(evs)} wedstrijden, allemaal live op <strong>ESPN</strong>."
                + (f" De opener is <strong>{timed[0]['title']}</strong>, {timed[0]['day_label']} om {timed[0]['time']}." if timed else "")
                + (f" Topper: <strong>{top['title']}</strong> ({top['day_label']}{', ' + top['time'] if top.get('start') else ''})." if top else ""))
        faq = [[f"Wanneer is Eredivisie speelronde {n}?", f"Van {span}."],
               [f"Op welke zender is speelronde {n} te zien?", "Alle Eredivisiewedstrijden zijn live te zien op ESPN (ESPN 1 tot en met 4)."]]
        if timed:
            faq.append([f"Hoe laat begint de eerste wedstrijd van speelronde {n}?", f"{timed[0]['title']} begint {timed[0]['day_label']} om {timed[0]['time']}."])
        idx = live_rounds.index(n)
        body = env.from_string(RONDE).render(n=n, evs=evs, lede=lede, faq=faq,
                                             prev=live_rounds[idx - 1] if idx > 0 else None, nxt=live_rounds[idx + 1] if idx + 1 < len(live_rounds) else None)
        write(path, f"Eredivisie speelronde {n}: programma, aftrap en zender",
              f"Eredivisie speelronde {n} ({span}): alle {len(evs)} wedstrijden met aftrap in Nederlandse tijd en zender (ESPN).",
              body, og="eredivisie", active="eredivisie", priority="0.8",
              jsonld=[crumbs(("Home", "/"), ("Eredivisie", "/eredivisie/"), (f"Speelronde {n}", path)), faq_ld(faq)] + [jsonld_event(e) for e in timed])
    (DIST / "_redirects").write_text("\n".join(redirects) + "\n", encoding="utf-8")

    # --- F1-stand (data/f1_standings.json, gevuld door pipeline/sources/f1.py)
    sf = ROOT / "data" / "f1_standings.json"
    if sf.exists():
        st = json.loads(sf.read_text(encoding="utf-8"))
        dr = st["drivers"]
        lead, second = dr[0], dr[1]
        fmt = lambda p: str(int(p)) if p == int(p) else str(p).replace('.', ',')
        lede = (f"Na race {st['round']} leidt <strong>{lead['name']}</strong> ({lead['team']}) met <strong>{fmt(lead['points'])} punten</strong>, "
                f"{fmt(lead['points'] - second['points'])} punten voor {second['name']}.")
        nl = [r for r in dr if r.get("nationality") == "Dutch"]
        for r in nl:
            lede += f" {r['name']} staat <strong>{r['pos']}e</strong> met {fmt(r['points'])} punten."
        f1fut = [e for e in events if e["sport"] == "f1" and e["upcoming"] and e.get("start")]
        nx = next((e for e in f1fut if e["dt"] > now), None)
        faq = [[f"Wie staat er bovenaan in de F1 stand {st['season']}?", f"{lead['name']} met {fmt(lead['points'])} punten, na race {st['round']}."]]
        faq += [[f"Hoeveel punten heeft {r['name']}?", f"{r['name']} staat {r['pos']}e met {fmt(r['points'])} punten en {r['wins']} overwinning(en)."] for r in nl]
        faq += [["Welk team leidt bij de constructeurs?", f"{st['constructors'][0]['name']} met {fmt(st['constructors'][0]['points'])} punten."]]
        fetched = datetime.fromisoformat(st["fetched_at"]).astimezone(NL)
        body = env.from_string(STAND).render(st=st, lede=lede, nx=nx, faq=faq, fetched=f"{d_label(fetched.date())}, {fetched.strftime('%H:%M')}")
        write("/formule-1/stand/", f"F1 stand {st['season']}: WK-stand coureurs en constructeurs",
              f"De actuele F1 stand {st['season']} na race {st['round']}: {lead['name']} leidt met {fmt(lead['points'])} punten. "
              "Alle coureurs en constructeurs, met zeges en punten.",
              body, og="formule-1", active="formule-1", priority="0.9",
              jsonld=[crumbs(("Home", "/"), ("Formule 1", "/formule-1/"), ("F1 stand", "/formule-1/stand/")), faq_ld(faq)])

    # --- overzichtspagina's op zoekvolume (data/pages.json): vandaag, op tv, kalender
    nav_parent = {u: subs[0][1] for _, _, subs in NAV for _, u in subs}
    for v in views:
        pk = v.get("peak")  # bv. /darts/vandaag/ heet tijdens het WK 'WK darts vandaag'
        if pk and any(e["tournament"] == pk["tournament"] and e["upcoming"] and e["day"] <= today + timedelta(days=1) and "loting" not in e["title"].lower() for e in events) \
                and any(e["tournament"] == pk["tournament"] and e["day"] >= today - timedelta(days=1) for e in events):
            v = {**v, **{k: pk[k] for k in ("title", "h1", "description") if k in pk}}
        if v.get("club"):
            pool = [e for e in events if v["club"] in e.get("clubs", [])]
            parent = f"/{v['club']}/"
        elif v.get("broadcaster"):  # zenderpagina: alles op deze zender, ook zonder Nederlanders (bv. UFC op HBO)
            pool = [e for e in events if e.get("broadcaster") == v["broadcaster"]]
            parent = "/vandaag/"
        else:
            pool = [e for e in events if e["sport"] in v["sports"]]
            parent = nav_parent.get(v["path"], f"/{SPORTS[v['sports'][0]]['page']}/")
        fut = [e for e in pool if e["upcoming"]]
        if v["mode"] == "kalender":
            lst = [e for e in pool if e["day"].year >= today.year + (1 if today.month == 12 and today.day > 7 else 0)
                   and (e.get("round") or "").startswith("Race") and "," not in (e.get("round") or "")] or fut
            lst = [e for e in lst if e["day"].year == 2027] or lst
        elif v["mode"] in ("vandaag", "zender"):
            lst = [e for e in fut if e["day"] <= today <= e["end_day"]]
        else:
            lst = [e for e in fut if e.get("start") and e.get("tv")][:40]
        soon = [e for e in fut if e["day"] > today][:12]
        nx = next((e for e in fut if e.get("start") and e["dt"] > now), None)
        tvs = sorted({e["tv"] for e in fut if e.get("tv")})
        name_l = v["name"] if v["name"] in ("Formule 1", "Ajax", "Feyenoord", "PSV", "AZ", "FC Twente", "FC Utrecht", "ESPN", "Ziggo Sport", "Viaplay", "NOS") else v["name"].lower()
        if v["mode"] == "vandaag":
            todays_t = [e for e in lst if e.get("start")]
            if todays_t:
                f = todays_t[0]
                lede = (f"Ja, er {'is' if len(lst) == 1 else 'zijn'} vandaag <strong>{len(lst)}</strong> "
                        f"{'wedstrijd' if len(lst) == 1 else 'wedstrijden/sessies'}. Als eerste: <strong>{f['title']}</strong> om "
                        f"<strong>{f['time']}</strong>{', live op <strong>' + f['tv_detail'] + '</strong>' if f.get('tv') else ''}.")
            elif lst:
                lede = f"Ja, vandaag staat <strong>{lst[0]['title']}</strong> op het programma. De exacte tijd volgt zodra die bekend is."
            elif nx:
                lede = (f"Nee, vandaag ({d_label(today)}) is er geen {name_l}. De eerstvolgende: <strong>{nx['title']}</strong>, "
                        f"<strong>{nx['day_label']} om {nx['time']}</strong>{', op ' + nx['tv_detail'] if nx.get('tv') else ''}.")
            else:
                lede = f"Nee, vandaag ({d_label(today)}) is er geen {name_l}."
            label = "Eerstvolgende"
        elif v["mode"] == "zender":
            zn = v["name"]
            todays_t = [e for e in lst if e.get("start")]
            if todays_t:
                f = todays_t[0]
                lede = (f"Vandaag op {zn}: <strong>{len(lst)}</strong> {'uitzending' if len(lst) == 1 else 'uitzendingen'} met Nederlandse sport. "
                        f"Als eerste: <strong>{f['title']}</strong> om <strong>{f['time']}</strong>{' op <strong>' + f['tv_detail'] + '</strong>' if f.get('tv_detail') and f['tv_detail'] != zn else ''}.")
            elif nx:
                lede = (f"Vandaag ({d_label(today)}) is er op {zn} geen wedstrijd of race met Nederlanders. De eerstvolgende uitzending: <strong>{nx['title']}</strong>, "
                        f"<strong>{nx['day_label']} om {nx['time']}</strong>{' op ' + nx['tv_detail'] if nx.get('tv_detail') else ''}.")
            else:
                lede = f"Vandaag ({d_label(today)}) is er op {zn} geen wedstrijd of race met Nederlanders."
            label = "Eerstvolgende uitzending"
        elif v["mode"] == "optv":
            lede = (f"{name_l} zie je in Nederland op <strong>{' en '.join(tvs)}</strong>. " if tvs else "") + (
                f"De eerstvolgende uitzending: <strong>{nx['title']}</strong>, {nx['day_label']} om <strong>{nx['time']}</strong>." if nx else "")
            label = "Eerstvolgende uitzending"
        else:
            lede = v.get("intro", "")
            label = "Eerstvolgende sessie"
        channels = []
        for key in sorted({e.get("broadcaster") for e in fut if e.get("tv")}):
            what = sorted({e.get("round") or e["sport_name"] for e in fut if e.get("broadcaster") == key})
            channels.append((broadcasters[key]["name"], ", ".join(what[:4])))
        if v["mode"] == "zender":
            zn = v["name"]
            _bc = broadcasters.get(v["broadcaster"], {})
            faq = [[f"Wat is er vandaag op {zn}?", re.sub(r"<[^>]+>", "", lede)],
                   [f"Welke sport zendt {zn} uit?", v["intro"]]] + ([[_bc["free_q"], _bc["free_a"]]] if _bc.get("free_q") else []) + [
                   [f"Hoe kijk je {zn}?", _bc.get("watch", v["intro"])],
                   [f"Wat is de volgende uitzending op {zn}?", f"{nx['title']}, {nx['day_label']} om {nx['time']} Nederlandse tijd." if nx else "Dat is nog niet bekend."]]
        elif v["mode"] == "vandaag":
            faq = [[f"Is er vandaag {name_l}?", re.sub(r"<[^>]+>", "", lede)],
                   [f"Hoe laat begint {name_l} de volgende keer?", f"{nx['title']} begint {nx['day_label']} om {nx['time']} Nederlandse tijd." if nx else "Dat is nog niet bekend."]]
        elif v["mode"] == "optv":
            faq = [[f"Op welke zender is {name_l} te zien?", f"In Nederland op {' en '.join(tvs)}." if tvs else "Dat staat bij elke wedstrijd zodra het bekend is."],
                   [f"Hoe laat is {name_l} op tv?", f"De eerstvolgende uitzending is {nx['title']}, {nx['day_label']} om {nx['time']}." if nx else "Zodra de tijden bekend zijn, staan ze hier."]]
        else:
            faq = [["Wanneer begint het F1-seizoen 2027?", "Op zondag 14 maart 2027 met de GP van Bahrein."],
                   ["Hoeveel races telt de F1-kalender 2027?", "24 Grands Prix, waarvan 10 met een sprintrace."],
                   ["Wanneer is de laatste race van 2027?", "Op 12 december 2027 in Abu Dhabi."]]
        related = [(x["h1"], x["path"]) for x in views if x["path"] != v["path"] and (x["path"].split("/")[1] == v["path"].split("/")[1]
                   or (v["mode"] == "zender" and x["mode"] == "zender"))]
        if v["mode"] == "zender":  # kruimelpad en link naar de algemene vandaag-pagina, niet 'Alles over ESPN'
            v = {**v, "name": "Sport op tv vandaag"}
            name_l = "Sport op tv vandaag"
            related.append(("Alle sport op tv vandaag", parent))
        else:
            related.append((f"Alles over {name_l}", parent))
        bc = broadcasters.get(v.get("broadcaster", ""), {}) if v.get("broadcaster") else {}
        bc_checked = (lambda c: f"{c.day} {MONTHS[c.month - 1]} {c.year}")(date.fromisoformat(bc["checked"])) if bc.get("checked") else ""
        body = env.from_string(VIEW).render(v=v, bc=bc, bc_checked=bc_checked, list=lst, soon=soon, nx=nx, lede=lede, label=label, channels=channels,
                                            faq=faq, related=related, parent=parent, today_label=d_label(today))
        lds = [crumbs(("Home", "/"), (name_l, parent), (v["h1"], v["path"])), faq_ld(faq)] + [jsonld_event(e) for e in lst[:20] if e.get("start")]
        title = v["title"] + (f" ({short_day(today)})" if v["mode"] in ("vandaag", "zender") else "")
        write(v["path"], f"{title} | hoelaatbegint.nl", v["description"], body, active=parent.strip("/"), jsonld=lds, priority="0.9")

    # --- agenda's
    nl_events = [e for e in events if e["nl"]]
    (DIST / "agenda" / "alles.ics").write_text(ics(nl_events, "Sport met Nederlanders · hoelaatbegint.nl"), encoding="utf-8")
    for key, s in SPORTS.items():
        f = DIST / "agenda" / f"{s['page']}.ics"
        if not f.exists():
            f.write_text(ics([e for e in events if e["sport"] == key], f"{s['name']} · hoelaatbegint.nl"), encoding="utf-8")
    for e in events:
        (DIST / "agenda" / f"{e['id']}.ics").write_text(ics([e], e["title"]), encoding="utf-8")
    host = BASE.split("://", 1)[1]
    write("/agenda/", "Sportagenda abonneren: alle wedstrijden in je agenda | hoelaatbegint.nl",
          "Abonneer je gratis op de sportagenda van hoelaatbegint.nl. Alle wedstrijden met Nederlanders vanzelf in je iPhone-, Google- of Outlook-agenda.",
          env.from_string(AGENDA).render(host=host), priority="0.6")

    # --- vaste pagina's
    fill = dict(owner=CONFIG["owner"], owner_first=CONFIG["owner"].split()[0], owner_url=CONFIG["owner_url"],
                photo=CONFIG.get("owner_photo", ""), linkedin=CONFIG.get("owner_linkedin", ""), instagram=CONFIG.get("instagram_url", ""),
                email=CONFIG["contact_email"], n_sports=len(SPORTS), n_events=len([e for e in upcoming_all if e.get("start") or e["day"] >= today]),
                sport_links=" · ".join(f'<a href="/{t_slug}/">{t["name"]}</a>' for t_slug, t in tournaments.items() if t_slug != "clubs"))
    write("/over/", "Over hoelaatbegint.nl: zo controleren we elke aanvangstijd", "Wat hoelaatbegint.nl is, hoe we aanvangstijden en zenders controleren, hoe we AI gebruiken en hoe je een fout meldt.",
          env.from_string(PAGE).render(h1="Over hoelaatbegint.nl", content=OVER.format(**fill)), priority="0.5",
          jsonld=[{"@context": "https://schema.org", "@type": "AboutPage", "url": BASE + "/over/", "mainEntity": {
              "@type": "Organization", "name": "hoelaatbegint.nl", "url": BASE, "logo": BASE + "/assets/logo.svg",
              "email": CONFIG["contact_email"], "sameAs": CONFIG.get("same_as", []),
              "founder": {"@type": "Person", "name": CONFIG["owner"], "url": CONFIG["owner_url"], "jobTitle": "SEO-specialist",
                          "sameAs": [x for x in (CONFIG.get("owner_linkedin"), CONFIG["owner_url"]) if x]}}}])
    # ---------------- Kijkgidsen ('formule 1 kijken' e.d.)
    gp = ROOT / "data" / "kijkgidsen.json"
    for slug, g in (json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {}).items():
        if slug.startswith("_"):
            continue
        f = g.get("filter", {})
        pool = [e for e in upcoming_all if e.get("start") and e["dt"] >= now - timedelta(hours=3)
                and (not f.get("sport") or e["sport"] in f["sport"]) and (not f.get("round") or f["round"] in (e.get("round") or "").lower())]
        pool = pool[:10]
        nx = next((e for e in pool if e["dt"] > now), None)
        _c = date.fromisoformat(g["checked"])
        body = env.from_string(KIJK).render(g=g, list=pool, nx=nx, checked=f"{_c.day} {MONTHS[_c.month - 1]} {_c.year}")
        write(g["path"], g["title"], g["description"], body, og=g.get("sport", "default"), priority="0.8",
              jsonld=[crumbs(("Home", "/"), ("Sport op tv", "/vandaag/"), (g["h1"], g["path"])), faq_ld(g["faq"])])

    # ---------------- /kijken/: één plek voor zenders en kijkgidsen (houdt het menu kort)
    KH = [("Zenders vandaag", [("ESPN programma vandaag", "/espn-programma-vandaag/", "Eredivisie en KNVB Beker"),
                               ("Ziggo Sport programma", "/ziggo-sport-programma/", "Champions League, Europa League, Conference League"),
                               ("Viaplay programma vandaag", "/viaplay-programma-vandaag/", "Formule 1 en darts"),
                               ("NOS sport vandaag", "/nos-sport-vandaag/", "Gratis: schaatsen, veldrijden, Leeuwinnen")]),
          ("Kijkgidsen: gratis of betaald?", [("Formule 1 kijken", "/formule-1-kijken/", "Viaplay, F1 TV Pro en Videoland"),
                                              ("Darts kijken", "/darts-kijken/", "WK darts en PDC op Viaplay en Viaplay TV"),
                                              ("Champions League kijken", "/champions-league-kijken/", "Ziggo Sport en gratis Ziggo Sport Free")])]
    hub_html = '<section class="hero"><div class="wrap"><div class="crumbs"><a href="/">Home</a> › Waar kijk je sport?</div><h1>Waar kijk je sport?</h1>' \
               '<p class="lede">Welke zender heeft welke sport, wat is gratis en wat staat er vandaag op. Alles in Nederlandse tijd en maandelijks gecontroleerd.</p></div></section><section><div class="wrap">'
    for h, links in KH:
        hub_html += f'<h2 style="margin-top:28px">{h}</h2><div class="hub">' + "".join(
            f'<a class="hub-i" href="{u}"><b>{n}</b><span>{d}</span></a>' for n, u, d in links) + "</div>"
    hub_html += "</div></section>"
    write("/kijken/", "Waar kijk je sport? Zenders, gratis en betaald | hoelaatbegint.nl",
          "Waar kijk je Formule 1, darts, Champions League en Eredivisie? Per zender het programma van vandaag en wat gratis of betaald is.",
          hub_html, priority="0.6", jsonld=[crumbs(("Home", "/"), ("Waar kijk je sport?", "/kijken/"))])
    # ---------------- Sportkalender
    kp = ROOT / "data" / "kalender_2027.json"
    if kp.exists():
        kd = json.loads(kp.read_text(encoding="utf-8"))
        today_nl = now.astimezone(NL).date()
        LBL = {"f1": "Formule 1", "clubs": "Voetbal", "voetbal": "Oranje", "leeuwinnen": "Leeuwinnen", "darts": "Darts", "schaatsen": "Schaatsen",
               "veldrijden": "Veldrijden", "hockey": "Hockey", "tennis": "Tennis", "wielrennen": "Wielrennen", "handbal": "Handbal"}
        items, months, cur = [], [], None
        for k in sorted(kd["events"], key=lambda x: x["start"]):
            d1, d2 = date.fromisoformat(k["start"]), date.fromisoformat(k["end"])
            it = dict(k, sport_label=LBL.get(k["sport"], k["sport"].capitalize()), past=d2 < today_nl, now=d1 <= today_nl <= d2,
                      days=(d1 - today_nl).days, d1=f"{d1.day} {MONTHS[d1.month - 1][:3]}",
                      d2=f"{d2.day} {MONTHS[d2.month - 1][:3]}" if d2 != d1 else None,
                      when=(f"{d1.day} {MONTHS[d1.month - 1]}" + (f" t/m {d2.day} {MONTHS[d2.month - 1]}" if d2 != d1 else "")))
            items.append(it)
            mk = f"{MONTHS[d1.month - 1].capitalize()} {d1.year}"
            if mk != cur:
                months.append((mk, [])); cur = mk
            months[-1][1].append(it)
        nxt = next((i for i in items if not i["past"] and not i["now"]), None)
        faq = [["Wat zijn de grootste sportevenementen van 2027?", "Met Nederlands belang onder meer: " + ", ".join(f"{i['title']} ({i['when']})" for i in items if i["sport"] in ("wielrennen", "leeuwinnen", "clubs", "schaatsen", "darts"))[:600] + "."],
               ["Is er in 2027 een Grand Prix in Zandvoort?", "Nee. 2026 was voorlopig de laatste Grand Prix van Nederland. Het F1-seizoen 2027 begint op 14 maart in Bahrein en eindigt op 12 december in Abu Dhabi."],
               ["Wanneer begint de Tour de France 2027?", "Op vrijdag 2 juli 2027 in Edinburgh. De Tour eindigt op zondag 25 juli in Parijs."]]
        ld_items = [{"@type": "ListItem", "position": n + 1, "item": {"@type": "SportsEvent", "name": i["title"], "startDate": i["start"], "endDate": i["end"],
                     "eventStatus": "https://schema.org/EventScheduled", "image": BASE + "/assets/og/default.png",
                     "description": f"{i['title']}, {i['when']}, {i['where']}.",
                     "location": {"@type": "Place", "name": i["where"], "address": i["where"]}}} for n, i in enumerate(items)]
        _c = date.fromisoformat("2026-12-01")
        body = env.from_string(KALENDER).render(year=2027, months=months, nxt=nxt, faq=faq, checked=f"{_c.day} {MONTHS[_c.month - 1]} {_c.year}")
        write("/sportkalender-2027/", "Sportkalender 2027: alle grote sportevenementen met Nederlanders",
              "De sportkalender van 2027: WK darts, schaatsen, Tour de France, Giro, Grand Slams, Champions League-finale, WK vrouwenvoetbal en meer, met data en aftellen.",
              body, priority="0.8", jsonld=[crumbs(("Home", "/"), ("Sportkalender 2027", "/sportkalender-2027/")), faq_ld(faq),
                                            {"@context": "https://schema.org", "@type": "ItemList", "name": "Sportkalender 2027", "itemListElement": ld_items}])
    write("/privacy/", "Privacy | hoelaatbegint.nl", "Privacyverklaring van hoelaatbegint.nl: geen cookies, geen tracking.",
          env.from_string(PAGE).render(h1="Privacy", content=PRIVACY.format(**fill)), priority="0.2")
    nf = base_tpl.render(title="Pagina niet gevonden | hoelaatbegint.nl", description="", path="/404", og="default", logo=logo, jsonld=[],
                         version=version, year=built.year, active=None, active_path="",
                         body='<section class="hero"><div class="wrap"><h1>Deze pagina begint nooit</h1><p class="lede">Hij bestaat niet (meer). Kijk bij <a href="/vandaag/">sport vandaag</a>.</p></div></section>')
    (DIST / "404.html").write_text(nf, encoding="utf-8")

    # --- sitemap, robots, llms.txt, data-export
    lastmod_file.write_text(json.dumps({p: v for p, v in lastmods.items() if any(p == x[0] for x in pages)}, indent=0), encoding="utf-8")
    groups = {"paginas": [p for p in pages if p[2] and not p[0].startswith("/wedstrijd/")],
              "wedstrijden": [p for p in pages if p[2] and p[0].startswith("/wedstrijd/")]}
    index_xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for name, items in groups.items():
        sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        sm += [f"<url><loc>{BASE}{p}</loc><lastmod>{lastmods[p][1]}</lastmod></url>" for p, _, _ in items]
        sm.append("</urlset>")
        (DIST / f"sitemap-{name}.xml").write_text("\n".join(sm), encoding="utf-8")
        newest = max((lastmods[p][1] for p, _, _ in items), default=stamp)
        index_xml.append(f"<sitemap><loc>{BASE}/sitemap-{name}.xml</loc><lastmod>{newest}</lastmod></sitemap>")
    index_xml.append("</sitemapindex>")
    (DIST / "sitemap.xml").write_text("\n".join(index_xml), encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    llms = ["# hoelaatbegint.nl", "", "> Aanvangstijden van sport met Nederlanders, in Nederlandse tijd (Europe/Amsterdam), met zender en scenario's. Elke 15 minuten bijgewerkt en bij twee bronnen gecontroleerd.", "", "## Sporten"]
    llms += [f"- [{t['name']}]({BASE}/{s}/): {t['description']}" for s, t in tournaments.items()]
    llms += ["", "## Data", f"- [Alle evenementen als JSON]({BASE}/data/events.json)", f"- [Agenda (iCal)]({BASE}/agenda/alles.ics)", f"- [Sport vandaag]({BASE}/vandaag/)"]
    (DIST / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")
    (DIST / "data").mkdir()
    shutil.copy(ROOT / "data" / "events.json", DIST / "data" / "events.json")
    # --- Instagram: afbeeldingen + RSS-feed die Zapier elke ochtend uitleest (social/posts/ wordt door daily-post.yml gevuld)
    from email.utils import format_datetime
    from xml.sax.saxutils import escape as xesc
    soc = DIST / "social"
    for sub in ("launch", "posts", "thumbs"):
        src = ROOT / "social" / sub
        if src.exists():
            (soc / sub).mkdir(parents=True, exist_ok=True)
            for f in list(src.glob("*.jpg")) + list(src.glob("*.mp4")):
                shutil.copy(f, soc / sub / f.name)
    def _when(f):
        ts = f.with_suffix(".ts")
        return int(ts.read_text()) if ts.exists() else int(f.stat().st_mtime)
    now_ts = int(datetime.now(UTC).timestamp())
    # Alleen posts waarvan het geplande tijdstip voorbij is: zo spreidt Zapier ze over de dag (update.yml bouwt elke 15 min)
    _pp = ROOT / "social" / "posts"
    # Sinds 11-12 alleen reels naar Instagram: foto-posts haalden 0-2 weergaven, reels 46-158 (screenshot Ronald). De .jpg's blijven
    # gemaakt (pop-up op de site gebruikt de nieuwste daily-*.jpg), maar staan niet meer in de feed. Terug: FEED_PHOTOS = True.
    FEED_PHOTOS = False
    posts = sorted((f for f in ((list(_pp.glob("*.jpg")) if FEED_PHOTOS else []) + list(_pp.glob("*.mp4"))) if _when(f) <= now_ts), key=_when, reverse=True)[:10] \
        if (ROOT / "social" / "posts").exists() else []
    items = []
    for f in posts:
        cap = f.with_suffix(".txt").read_text(encoding="utf-8") if f.with_suffix(".txt").exists() else ""
        when = datetime.fromtimestamp(_when(f), UTC)
        url = f"https://hoelaatbegint.pages.dev/social/posts/{f.name}"
        items.append(f"<item><title>{xesc(f.stem)}</title><link>{url}</link><guid isPermaLink=\"false\">{xesc(f.stem)}</guid>"
                     f"<pubDate>{format_datetime(when)}</pubDate><description>{xesc(cap)}</description>"
                     f"<enclosure url=\"{url}\" type=\"{'video/mp4' if f.suffix == '.mp4' else 'image/jpeg'}\" length=\"{f.stat().st_size}\"/></item>")
    soc.mkdir(exist_ok=True)
    (soc / "feed.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>hoelaatbegint Instagram</title>'
                                  f'<link>{BASE}</link><description>Instagram-posts van hoelaatbegint.nl</description>{"".join(items)}</channel></rss>', encoding="utf-8")
    if os.environ.get("INDEXNOW_KEY"):
        (DIST / f"{os.environ['INDEXNOW_KEY'].strip()}.txt").write_text(os.environ["INDEXNOW_KEY"].strip())
    (DIST / "_headers").write_text("/agenda/*\n  Content-Type: text/calendar; charset=utf-8\n  Cache-Control: public, max-age=900\n/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n"
        "https://hoelaatbegint.pages.dev/*\n  X-Robots-Tag: noindex\nhttps://:hash.hoelaatbegint.pages.dev/*\n  X-Robots-Tag: noindex\n"
        "https://www.hoelaatbegint.nl/*\n  X-Robots-Tag: noindex\n", encoding="utf-8")
    print(f"{len(pages)} pagina's gebouwd in {DIST}")

    if "--og" in sys.argv:
        make_og(tournaments)
    else:
        og_src = ROOT / "site" / "og"
        if og_src.exists():
            shutil.copytree(og_src, DIST / "assets" / "og", dirs_exist_ok=True)


def make_og(tournaments):
    """Deelafbeeldingen (1200x630) per toernooi + standaard. Worden in site/og/ bewaard."""
    from playwright.sync_api import sync_playwright
    out = ROOT / "site" / "og"
    out.mkdir(exist_ok=True)
    fonts = (ROOT / "site" / "assets" / "fonts").as_uri()
    logo = (ROOT / "site" / "assets" / "logo.svg").read_text()
    items = {"default": ("Hoe laat begint het?", "Alle sport met Nederlanders, in Nederlandse tijd")}
    for s, t in tournaments.items():
        items[s] = (t["h1"], t["facts"][0][1])
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 630})
        for key, (h, sub) in items.items():
            tmp = out / "_tmp.html"
            tmp.write_text(f"""<html><head><style>
@font-face{{font-family:B;font-weight:800;src:url({fonts}/barlow-condensed-latin-800-normal.woff2)}}
@font-face{{font-family:I;font-weight:500;src:url({fonts}/inter-latin-500-normal.woff2)}}
body{{margin:0;width:1200px;height:630px;background:#0E1A2B;color:#F6F4EF;font-family:I;position:relative;overflow:hidden}}
.ring{{position:absolute;right:-160px;top:-160px;width:620px;height:620px;border-radius:50%;border:44px solid rgba(255,106,19,.16)}}
.logo{{position:absolute;left:72px;top:64px;display:flex;align-items:center;gap:16px;font:800 40px B}}
.logo svg{{width:64px;height:64px}} .logo i{{font-style:normal;color:#FF6A13}}
h1{{position:absolute;left:72px;right:120px;top:190px;margin:0;font:800 96px/0.95 B;text-transform:uppercase}}
p{{position:absolute;left:72px;bottom:70px;margin:0;font-size:34px;color:#FF6A13}}
</style></head><body><div class="ring"></div><div class="logo">{logo}<span>hoelaatbegint<i>.nl</i></span></div><h1>{escape(h)}</h1><p>{escape(sub)}</p></body></html>""", encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(out / f"{key}.png"))
        b.close()
    (out / "_tmp.html").unlink(missing_ok=True)
    shutil.copytree(out, DIST / "assets" / "og", dirs_exist_ok=True)
    print(f"{len(items)} deelafbeeldingen gemaakt")


if __name__ == "__main__":
    main()
