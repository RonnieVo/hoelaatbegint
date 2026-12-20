"""AI-controle: Claude zoekt officiële bronnen en levert strikte JSON met bevestigde tijden.

Voor sporten zonder goede API (darts, handbal, hockey, schaatsen, veldrijden, Leeuwinnen).
Sleutel: ANTHROPIC_API_KEY. Zuinige stand (standaard):
- elk toernooi met een evenement in de komende 14 dagen: 1 controle per dag (06:00 UTC);
- toernooien met een Nederlandse wedstrijd vandaag of morgen: extra controle om 16:00 UTC;
- toernooien zonder evenementen binnen 14 dagen: 1 keer per week (maandag).
Kosten bij deze stand: grofweg 5 tot 8 controles per dag. Zet AI_VERIFY_MODE=intensief voor 5 keer per dag.

Regels voor het model:
- alleen tijden die op minimaal één officiële bron staan (organisator, bond, rechthebbende zender);
- per evenement de bron-URL's meegeven; met twee onafhankelijke bronnen geldt het als bevestigd;
- nooit gokken: onbekende tijd = alleen datum.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import Skip
try:
    from ai_usage import log as _log
except ImportError:
    try:
        from pipeline.ai_usage import log as _log
    except ImportError:
        from ..ai_usage import log as _log  # type: ignore

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
CHEAP_MODEL = os.environ.get("CLAUDE_CHEAP_MODEL", "claude-haiku-5-5")
INTENSIVE_HOURS = {5, 9, 13, 17, 21}  # UTC, alleen bij AI_VERIFY_MODE=intensief
# Zuinig sinds 13-12-2026 (maandlimiet $30 was op 13-12 al bereikt; controles kostten $3-5/dag):
# Sonnet alleen waar fouten pijn doen (WK darts-uitslagen, Oranje), de rest Haiku; 2 zoekopdrachten (WK darts 3);
# 16:00-controle alleen voor Oranje/Leeuwinnen/beker; dag- en maandplafond op basis van data/ai_usage.json.
SONNET_TASKS = {"wk-darts", "nederlands-elftal", "oranje-leeuwinnen"}
EVENING_TASKS = {"nederlands-elftal", "oranje-leeuwinnen", "knvb-beker"}
MAX_SEARCHES = int(os.environ.get("AI_MAX_SEARCHES", "2"))
DAY_BUDGET = float(os.environ.get("AI_DAY_BUDGET", "1.0"))
PRIORITY = ["wk-darts", "knvb-beker", "clubs", "nederlands-elftal", "oranje-leeuwinnen", "glory", "ufc", "rico-verhoeven", "schaatsen"]
MONTH_BUDGET = float(os.environ.get("AI_MONTH_BUDGET", "38"))
DARTS_RESERVE = 4.0  # december: laatste $4 van het maandbudget alleen voor de WK-dartsuitslagen
ROOT = Path(__file__).resolve().parents[2]

TASKS = {
    "wk-darts": "PDC WK darts 2027 (Alexandra Palace, 11 dec 2026 – 3 jan 2027). De loting is op 30 november verricht. UITSLAGEN: vul bij elke al gespeelde wedstrijd van een Nederlander 'result' (setstand in titelvolgorde, bv. '3-1') en 'winner' (volledige naam), alleen volgens pdc.tv, dartsnieuws.com of nos.nl, nooit van een goksite. Voeg na een gewonnen partij de wedstrijd in de volgende ronde toe zodra die bekend is. Zodra de PDC het sessieschema heeft gepubliceerd: elke wedstrijd met een Nederlandse speler als apart item, titel 'Speler – Tegenstander' (bv. 'Gian van Veen – Fred Krueger', 'Wessel Nijman – Jamai van den Herik'), participants met de Nederlander(s), round 'Ronde 1', start = starttijd van de SESSIE (middag 13:30 of avond 20:00 NL-tijd, in UTC), tv Viaplay. Nederlanders: Van Veen, Van Gerwen, Nijman, Van den Herik, Noppert, Doets, Wattimena, Van Duijvenbode, Zonneveld, Van Barneveld, Kist, Van Schie, Van der Velde, Kuivenhoven, Veenstra, Merkx, Kosters, De Zwaan. Bronnen: pdc.tv, viaplay.nl, dartsnieuws.com.",
    "rico-verhoeven": "Het eerstvolgende gevecht van Rico Verhoeven (boksen of kickboksen), als het officieel is aangekondigd. Geef de datum; geef 'start' alleen met de verwachte opkomsttijd van zijn gevecht in UTC als die door organisator of zender is genoemd. Titel als 'Rico Verhoeven – Deontay Wilder'. Met Nederlandse zender (broadcaster of tv_detail, bv. 'DAZN (pay-per-view)'), city, venue en participants ['Rico Verhoeven']. Niets verzinnen: geen bevestigd gevecht = geen item. Bronnen: ad.nl, telegraaf.nl, nos.nl, dazn.com, box.live.",
    "glory": "Alle Glory Kickboxing-evenementen (Collision, genummerde Glory-avonden, Glory Rivals) in de komende 75 dagen. Per avond twee items als de tijden bekend zijn: de uitzending/voorrondes en de main card, met de Nederlandse aanvangstijd en de Nederlandse zender (KIJK, Veronica, ...). Titel als 'Glory Collision 10: Kromah – Plazibat' (main event) of 'Glory Collision 10: voorrondes'. Bronnen: glorykickboxing.com, kijk.nl, talpa.com, ziggo.nl.",
    "ufc": "Alle UFC-evenementen in de komende 45 dagen: genummerde UFC-avonden (PPV) en Fight Nights. Per evenement één item met de aanvang van de MAIN CARD in Nederlandse tijd (let op: avonden in de VS vallen in de nacht van zaterdag op zondag, dan is de datum de zondag) en de Nederlandse zender (meestal HBO Max met Sport add-on, soms Eurosport 1). Titel als 'UFC 335: Oliveira – Lopes'. Zet nl=true en participants alleen als er een Nederlandse vechter op de kaart staat (bv. Reinier de Ridder). Bronnen: ufc.com, ziggo.nl/entertainment/sport/ufc, hbomax.com.",
    "pdc-toernooien": "Alle andere PDC-darttoernooien die op tv komen (NIET het WK): o.a. Players Championship Finals, The Masters, Premier League Darts, UK Open, World Matchplay, World Grand Prix, European Championship, Grand Slam of Darts en World Series-events, in de komende 45 dagen. Geef per sessie de dag en starttijd van de sessie, met de Nederlanders die spelen. Bronnen: pdc.tv, viaplay.nl, dartsnieuws.com.",
    "ek-handbal-vrouwen": "EK handbal vrouwen 2026, wedstrijden van Nederland (poule D in Brno, daarna hoofdronde Katowice). Bronnen: eurohandball.com, handbal.nl, ziggo.nl.",
    "hockey": "FIH Pro League 2026-27, alle wedstrijden van de Nederlandse mannen en vrouwen met aanvangstijd. Bronnen: fih.hockey, knhb.nl.",
    "schaatsen": "Langebaanschaatsen 2026-27: wereldbekers, NK en EK, met starttijden per dag. Bronnen: isu.org, knsb.nl, schaatsen.nl, nos.nl.",
    "veldrijden": "UCI Wereldbeker veldrijden 2026-27: starttijden van de elitewedstrijden (mannen en vrouwen). Bronnen: uci.org, sporza.be, nos.nl.",
    "clubs": "ALLE Nederlandse clubs in Europa (Champions League, Europa League, Conference League: o.a. Ajax, Feyenoord, PSV, AZ, FC Twente, NEC, FC Utrecht): wedstrijden in de komende 30 dagen, met aanvangstijd en zender. Geen Eredivisie en geen KNVB-beker (die komen uit een andere bron). Zet in 'participants' de Nederlandse club(s). Bronnen: uefa.com, knvb.nl, ziggo.nl, espn.nl.",
    "knvb-beker": "Eurojackpot KNVB Beker 2026/27 (mannen): ALLE wedstrijden van de lopende en eerstvolgende ronde (ook amateurclubs), met aanvangstijd en zender (ESPN of geen uitzending). Na een loting de nieuwe wedstrijden zodra de KNVB de tijden heeft vastgelegd. Titel als 'Ajax – FC Den Bosch', round als 'Tweede ronde' of 'Achtste finale'. Bronnen: eurojackpotknvbbeker.nl, knvb.nl, ziggo.nl, espn.nl.",
    "nederlands-elftal": "Het Nederlands elftal (MANNEN, geen vrouwen): eerstvolgende wedstrijden, lotingen, aanvangstijden en zender. Bronnen: onsoranje.nl, knvb.nl, uefa.com, nos.nl.",
    "oranje-leeuwinnen": "De Oranje Leeuwinnen (Nederlands VROUWENelftal): eerstvolgende wedstrijden, lotingen, aanvangstijden en zender. Zet '(vrouwen)' niet in de titel; de pagina is al voor vrouwen. Bronnen: onsoranje.nl, knvb.nl, uefa.com, fifa.com, nos.nl.",
}

ALLOWED_SPORTS = {"leeuwinnen", "darts", "handbal", "hockey", "schaatsen", "veldrijden", "voetbal", "f1", "clubs"}
TASK_SPORT = {"rico-verhoeven": "boksen", "glory": "glory", "ufc": "ufc", "clubs": "clubs", "knvb-beker": "clubs", "wk-darts": "darts", "pdc-toernooien": "darts", "ek-handbal-vrouwen": "handbal", "hockey": "hockey", "schaatsen": "schaatsen",
              "veldrijden": "veldrijden", "nederlands-elftal": "voetbal", "oranje-leeuwinnen": "leeuwinnen"}

SCHEMA = """Geef als antwoord ALLEEN één codeblok ```json ... ``` met een JSON-array, zonder uitleg of bronvermelding erbuiten.
Gebruik in tekstwaarden geen dubbele aanhalingstekens. Elk element:
{"id": "<stabiele id, hergebruik bestaande id als het hetzelfde evenement is>",
 "sport": "darts|handbal|hockey|schaatsen|veldrijden|voetbal|glory|ufc|boksen", "tournament": "<slug>",
 "title": "<korte Nederlandse titel zonder uitleg tussen haakjes, bijv. 'Nederland – Kroatië' of 'Michael van Gerwen – Luke Woodhouse'; bij vrouwenteams: 'Nederland – Slovenië (vrouwen)'>",
 "start": "<ISO-8601 in UTC met Z, alleen als de tijd officieel bevestigd is>",
 "date": "<YYYY-MM-DD als de tijd nog niet bekend is>", "end_date": "<optioneel>",
 "round": "...", "city": "...", "venue": "...", "participants": ["<Nederlandse deelnemers>"],
 "home": "...", "away": "...", "broadcaster": "viaplay|ziggo|nos|espn|hbo|kijk",
 "nl": true, "sources": ["<url>", "<url>"],
 "result": "<ALLEEN bij een gespeelde wedstrijd met officiële uitslag: eindstand in de volgorde van de titel, bv. '3-1'>",
 "winner": "<ALLEEN bij een gespeelde wedstrijd: volledige naam van de winnaar>"}"""


def spent(now):
    """(vandaag, deze maand) in $ volgens data/ai_usage.json (eigen schatting, Anthropic telt iets hoger)."""
    try:
        data = json.loads((ROOT / "data" / "ai_usage.json").read_text())
    except Exception:
        return 0.0, 0.0
    tot = lambda d: sum(r.get("usd", 0) for r in d.values())
    return (tot(data.get(now.strftime("%Y-%m-%d"), {})),
            sum(tot(v) for k, v in data.items() if k.startswith(now.strftime("%Y-%m"))))


def pending_result(e, now):
    """Dartspartij van een Nederlander die ruim 5 uur geleden begon (sessie voorbij) en nog geen winnaar heeft."""
    return (e.get("tournament") == "wk-darts" and bool(e.get("participants")) and not e.get("winner")
            and (now - timedelta(days=12)).strftime("%Y-%m-%dT%H:%M") <= (e.get("start") or "") <= (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"))


def due(known, now, slug=""):
    """Bepaalt per toernooi of er nu een controle moet draaien (zuinige stand)."""
    force = os.environ.get("AI_VERIFY_FORCE")
    if force:
        return force == slug if force in TASKS else True
    if now.minute >= 15:  # één keer per uur-slot, niet elke 15 minuten
        return False
    if os.environ.get("AI_VERIFY_MODE") == "intensief":
        return now.hour in INTENSIVE_HOURS
    def day(e):
        return (e.get("start") or e.get("date") or "")[:10]
    soon = [e for e in known if day(e) <= (now + timedelta(days=14)).strftime("%Y-%m-%d")]
    hot = [e for e in known if e.get("nl") and day(e) in (now.strftime("%Y-%m-%d"), (now + timedelta(days=1)).strftime("%Y-%m-%d"))]
    if slug == "wk-darts":  # 05 UTC = vóór de dagpost; daarna (en 's avonds) opnieuw zolang er een uitslag ontbreekt (20-12)
        return (now.hour == 5 and bool(soon)) or (now.hour in (6, 7, 8, 18) and any(pending_result(e, now) for e in known))
    if now.hour == 6 and (soon or now.weekday() == 0):
        return True
    return now.hour == 16 and bool(hot) and slug in EVENING_TASKS


class LimitReached(Exception):
    pass


def ask(task, known, slug=""):
    key = os.environ.get("ANTHROPIC_API_KEY")
    prompt = (f"Je controleert sportdata voor hoelaatbegint.nl. Datum vandaag: {datetime.now(timezone.utc):%Y-%m-%d}.\n"
              f"Opdracht: {task}\n\nWat we nu hebben (JSON):\n{json.dumps(known, ensure_ascii=False)[:12000]}\n\n"
              f"Zoek op het web naar de actuele, officiële informatie. Neem bestaande evenementen over als ze kloppen "
              f"(met dezelfde id), corrigeer ze als een officiële bron iets anders zegt, en voeg nieuwe toe.\n{SCHEMA}")
    if slug == "wk-darts":  # kort antwoord: op 18-20 december was het antwoord drie dagen onleesbaar
        prompt += ("\nUITZONDERING voor deze opdracht: geef alleen evenementen terug die nieuw zijn of waarvan iets wijzigt "
                   "(uitslag, tijd, tegenstander). Ongewijzigde evenementen laat je weg; niets gewijzigd = []. "
                   "Houd bij bestaande evenementen de id en de volgorde van de namen in de titel aan.")
    model = MODEL if slug in SONNET_TASKS else CHEAP_MODEL
    for attempt in (0, 1):
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=600, headers={
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": model, "max_tokens": 16000,
                  "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": MAX_SEARCHES + (slug == "wk-darts")}],
                  "messages": [{"role": "user", "content": prompt}]})
        if r.status_code in (400, 402, 429) and re.search(r"limit|credit|balance", r.text, re.I):
            raise LimitReached(r.text[:200])
        if r.status_code in (400, 404) and model != MODEL:  # goedkoop model niet beschikbaar: één keer met Sonnet
            print(f"  ai {slug}: {model} gaf {r.status_code}, opnieuw met {MODEL}")
            model = MODEL
            continue
        break
    r.raise_for_status()
    _log(r.json(), 'controle', model)
    text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
    try:
        return parse_array(text)
    except ValueError as ex:
        raise ValueError(f"{ex} (stop_reason={r.json().get('stop_reason')}, {len(text)} tekens, einde: {text[-80:]!r})")


def parse_array(text):
    """Haalt de JSON-array uit het antwoord, ook als er tekst of citaties omheen staan."""
    fenced = re.findall(r"```(?:json)?\s*([\s\S]*?)```", text)
    candidates = fenced + [text]
    dec = json.JSONDecoder()
    for c in candidates:
        for i, ch in enumerate(c):
            if ch != "[":
                continue
            try:
                val, _ = dec.raw_decode(c[i:])
            except ValueError:
                continue
            if isinstance(val, list) and (not val or isinstance(val[0], dict)):
                return val
    raise ValueError("geen geldige JSON-array in het AI-antwoord")


def valid(e):
    if not e.get("id") or not e.get("title") or not (e.get("start") or e.get("date")):
        return False
    if e.get("start") and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?Z", e["start"]):
        return False
    return bool(e.get("sources"))


def fetch(existing):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise Skip("geen ANTHROPIC_API_KEY")
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    out, ran = [], 0
    day_usd, month_usd = spent(now)
    if month_usd >= MONTH_BUDGET and not os.environ.get("AI_VERIFY_FORCE"):
        raise Skip(f"maandbudget op (${month_usd:.2f} van ${MONTH_BUDGET:.0f})")
    for slug, task in sorted(TASKS.items(), key=lambda kv: PRIORITY.index(kv[0]) if kv[0] in PRIORITY else 99):  # belangrijkste eerst (dagplafond)
        if day_usd >= DAY_BUDGET and not os.environ.get("AI_VERIFY_FORCE"):
            print(f"  ai {slug}: overgeslagen (dagbudget ${DAY_BUDGET} op)")
            continue
        if slug != "wk-darts" and month_usd >= MONTH_BUDGET - DARTS_RESERVE and now.month == 12 and not os.environ.get("AI_VERIFY_FORCE"):
            print(f"  ai {slug}: overgeslagen (laatste ${DARTS_RESERVE:.0f} van de maand is voor WK darts)")
            continue
        if slug == "pdc-toernooien":  # alle darts behalve het WK (ook toernooien met een eigen pagina)
            known = [e for e in existing if e.get("sport") == "darts" and e.get("tournament") != "wk-darts" and (e.get("end_date") or e.get("date") or e.get("start", ""))[:10] >= today]
        elif slug == "wk-darts":  # ook de wedstrijden van de afgelopen 2 dagen: daar moet de uitslag bij
            since = (now - timedelta(days=2)).strftime("%Y-%m-%d")
            known = [e for e in existing if e.get("tournament") == slug and ((e.get("date") or e.get("start", ""))[:10] >= since or pending_result(e, now))]
            known = [{k: v for k, v in e.items() if k not in ("take", "take_short", "take_date", "preview", "preview_sources")} for e in known]
        else:
            known = [e for e in existing if e.get("tournament") == slug and (e.get("end_date") or e.get("date") or e.get("start", ""))[:10] >= today]
        known_t = {e["id"]: e.get("tournament") for e in known}
        if not due(known, now, slug):
            continue
        ran += 1
        try:
            answer = ask(task, known, slug)
            day_usd, month_usd = spent(now)
        except LimitReached as ex:  # limiet bij Anthropic: niet nog 10 keer proberen
            print(f"  ai: gestopt, limiet bij Anthropic ({ex})")
            break
        except Exception as ex:  # één toernooi dat faalt mag de rest niet stoppen
            print(f"  ai {slug}: overgeslagen ({ex!r})")
            continue
        print(f"  ai {slug}: {len(answer)} evenementen")
        for e in answer:
            if valid(e):
                e["title"] = re.sub(r"\s*\([^)]*\)\s*$", lambda m: m.group(0) if "vrouwen" in m.group(0) else "", e["title"]).strip()
                e["tournament"] = known_t.get(e["id"], slug)  # AI mag geen eigen paginanamen verzinnen
                if e.get("sport") not in ALLOWED_SPORTS:
                    e["sport"] = TASK_SPORT[slug]
                e["source"] = e["sources"][0]
                if slug == "clubs":  # Europese clubduels zijn nooit Oranje (2-12: Sint-Truiden – Ajax kwam als 'voetbal' binnen)
                    e["sport"] = "clubs"
                if slug == "knvb-beker":  # bekerduels ook op de pagina's van Ajax/Feyenoord/PSV
                    e["sport"] = "clubs"
                    e["clubs"] = [c for c, n in (("ajax", "Ajax"), ("feyenoord", "Feyenoord"), ("psv", "PSV")) if re.search(rf"\b{n}\b", e["title"])]
                out.append(e)
    if not ran:
        raise Skip("geen controle gepland op dit moment")
    return out
