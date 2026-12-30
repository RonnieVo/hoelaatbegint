"""Dagelijks lijstje: welke pagina's Ronald vandaag in Search Console laat indexeren (max 3).

Draait via index-tips.yml (gestart door de dagelijkse geplande Claude-taak, die het lijstje als pushmelding stuurt).
Zonder INDEX_TIPS_FORCE alleen na 08:00 NL en één keer per dag (data/index_tips_state.json).
Kandidaten: pagina's van wat er de komende 3 dagen gebeurt (toernooi-/clubpagina + wedstrijdpagina), plus de homepage.
Alleen URL's die in de live sitemap staan (= indexeerbaar). Per kandidaat de URL Inspection API: niet geïndexeerd of
langer dan 5 dagen niet gecrawld = aanvragen waard. Dezelfde URL hooguit 1x per 7 dagen. Niets nodig = geen mail.

Handmatig testen: INDEX_TIPS_FORCE=1 INDEX_TIPS_DRY=1 python pipeline/index_tips.py
"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "index_tips_state.json"
SITE = "sc-domain:hoelaatbegint.nl"
BASE = "https://hoelaatbegint.nl"
NL = ZoneInfo("Europe/Amsterdam")
FORCE = os.environ.get("INDEX_TIPS_FORCE") == "1"
DRY = os.environ.get("INDEX_TIPS_DRY") == "1"
MAX = 3


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"last_sent": None, "requested": {}}


def sitemap_urls():
    urls = set()
    for sm in ("sitemap-paginas.xml", "sitemap-wedstrijden.xml"):
        r = requests.get(f"{BASE}/{sm}", timeout=20)
        if r.ok:
            urls |= {u.replace(BASE, "") for u in re.findall(r"<loc>([^<]+)</loc>", r.text)}
    return urls


def candidates(today):
    """(url, reden, prioriteit) voor wat er de komende 3 dagen speelt; lager = belangrijker."""
    ev = json.loads((ROOT / "data" / "events.json").read_text())
    ev = ev if isinstance(ev, list) else ev.get("events", [])
    tours = json.loads((ROOT / "data" / "tournaments.json").read_text())
    out = {}
    for e in ev:
        st = e.get("start") or (e.get("date") and e["date"] + "T12:00:00Z")
        if not st or not e.get("nl", True):
            continue
        d = datetime.fromisoformat(st.replace("Z", "+00:00")).astimezone(NL).date()
        days = (d - today).days
        if not 0 <= days <= 3:
            continue
        label = "vandaag" if days == 0 else "morgen" if days == 1 else f"over {days} dagen"
        t = tours.get(e.get("tournament"), {})
        if t.get("slug"):
            u = f"/{t['slug']}/"
            out.setdefault(u, (u, f"{t.get('name', e['tournament'])}: {e['title']} ({label})", days))
        if e.get("page") and e.get("start"):
            u = f"/wedstrijd/{e['page']}/"
            out.setdefault(u, (u, f"{e['title']} ({label})", days + 0.5))
    out.setdefault("/", ("/", "homepage (overzicht van vandaag)", 5))
    return sorted(out.values(), key=lambda x: x[2])


def inspect(session, path):
    r = session.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                     json={"inspectionUrl": BASE + path, "siteUrl": SITE, "languageCode": "nl"}, timeout=30)
    if r.status_code != 200:
        return None
    return r.json().get("inspectionResult", {}).get("indexStatusResult", {})


NO_KIJK = {"handbal"}  # Ronald 11-12: geen verstand van handbal, daar geen kijk vragen
BIG = {"Nederland": 3, "Ajax": 2, "Feyenoord": 2, "PSV": 2, "AZ": 1, "Twente": 1}


def print_kijk_gezocht(now):
    """Wedstrijden van vandaag (nog niet begonnen) en morgen zonder 'De kijk van Ronald', grootste eerst, max 4."""
    ev = json.loads((ROOT / "data" / "events.json").read_text())
    ev = ev if isinstance(ev, list) else ev.get("events", [])
    tours = json.loads((ROOT / "data" / "tournaments.json").read_text())
    nl_darts = list(tours.get("wk-darts", {}).get("draw", {})) + ["WK darts"]
    out = []
    for e in ev:
        if not (e.get("start") or e.get("date")) or not e.get("nl", True) or e.get("take") or e.get("sport") in NO_KIJK:
            continue
        if e.get("start"):
            dt = datetime.fromisoformat(e["start"].replace("Z", "+00:00")).astimezone(NL)
            if dt < now + timedelta(hours=4):
                continue
        else:  # alleen datum bekend (bv. WK-darts-partij zonder sessietijd): tijd volgt
            if not e.get("participants"):
                continue
            dt = datetime.fromisoformat(e["date"] + "T23:59:00").replace(tzinfo=NL)
            if dt.date() < now.date():
                continue
        if (dt.date() - now.date()).days > 1:
            continue
        w = max([v for k, v in BIG.items() if k in e["title"]] or [0]) + (2 if e.get("sport") in ("voetbal", "leeuwinnen") else 0) \
            + (1 if e.get("tournament") == "wk-darts" and any(n in e["title"] for n in nl_darts) else 0)
        if w == 0 and e.get("sport") not in ("handbal", "f1"):
            continue
        out.append((-w, dt, e))
    out.sort(key=lambda x: (x[0], x[1]))
    print("\nKIJK-GEZOCHT:")
    if not out:
        print("(geen)")
    for _, dt, e in out[:4]:
        dag = "vandaag" if dt.date() == now.date() else "morgen"
        feit = " ".join(re.split(r"(?<=[.!?])\s+", e.get("preview") or "")[:2]).strip()
        if feit and not any(w in feit for w in e["title"].replace(" – ", " ").split() if len(w) > 3):
            feit = ""
        tijd = f"{dt:%H:%M}" if e.get("start") else "tijd volgt"
        print(f"- {e['title']} ({dag} {tijd}) | id={e['id']} | {feit or 'geen voorbeschouwing'}")


def main():
    now = datetime.now(NL)
    today = now.date()
    state = load_state()
    if not FORCE and (now.hour < 8 or state.get("last_sent") == str(today)):
        return
    if not os.environ.get("GSC_SERVICE_ACCOUNT_JSON"):
        print("index_tips: geen GSC-sleutel, overgeslagen")
        return
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_info(
        json.loads(os.environ["GSC_SERVICE_ACCOUNT_JSON"]), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    s = AuthorizedSession(creds)

    live = sitemap_urls()
    recent = {u for u, d in state.get("requested", {}).items() if date.fromisoformat(d) > today - timedelta(days=7)}
    picks, checked = [], 0
    for path, why, _ in candidates(today):
        if len(picks) >= MAX or checked >= 20:
            break
        if path not in live or path in recent:
            continue
        checked += 1
        res = inspect(s, path)
        if res is None:
            continue
        verdict = res.get("verdict")
        cov = res.get("coverageState", "")
        crawl = res.get("lastCrawlTime")
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(crawl.replace("Z", "+00:00"))).days if crawl else None
        if verdict != "PASS":
            status = cov or "niet geïndexeerd"
        elif age is None or age >= 5:
            status = f"geïndexeerd, maar {age} dagen niet bekeken door Google" if age is not None else "geïndexeerd, nooit gecrawld"
        else:
            print(f"index_tips: {path} ok ({age} d geleden gecrawld)")
            continue
        picks.append((path, why, status))

    print_kijk_gezocht(now)
    state["last_sent"] = str(today)
    if picks:
        lines = [f"Goedemorgen Ronald,\n\nLaat vandaag deze {len(picks)} pagina('s) indexeren in Search Console. "
                 "Klik op de link, wacht tot de controle klaar is en klik op 'Indexering aanvragen'.\n"]
        for i, (path, why, status) in enumerate(picks, 1):
            link = ("https://search.google.com/search-console/inspect?resource_id=" + quote(SITE, safe="")
                    + "&id=" + quote(BASE + path, safe=""))
            lines.append(f"{i}. {BASE}{path}\n   Waarom: {why}\n   Status nu: {status}\n   Direct openen: {link}\n")
            state.setdefault("requested", {})[path] = str(today)
        lines.append("Meer dan 3 per dag heeft geen zin. Niets in de mail = vandaag niets nodig.\n\nGroet, Claude (hoelaatbegint.nl)")
        body = "\n".join(lines)
        print(body)
        if not DRY:
            sys.path.insert(0, str(ROOT / "pipeline"))
            from notify import send_mail
            send_mail(f"Vandaag indexeren: {len(picks)} pagina('s) – hoelaatbegint.nl", body)
    else:
        print("index_tips: vandaag niets nodig")
    state["requested"] = {u: d for u, d in state.get("requested", {}).items() if date.fromisoformat(d) > today - timedelta(days=30)}
    if not DRY:
        STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
