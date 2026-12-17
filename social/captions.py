"""Gedeelde caption-hulpjes voor posts en reels: sport-emoji per regel en de juiste hashtags per competitie.

Les van 2-12-2026: een KNVB-bekerduel kreeg #eredivisie. Hashtags komen daarom uit toernooi/ronde, niet uit de sport.
"""
import re
import unicodedata

EMOJI = {"clubs": "⚽", "voetbal": "⚽", "leeuwinnen": "🦁", "f1": "🏎️", "darts": "🎯", "schaatsen": "⛸️",
         "veldrijden": "🚴", "handbal": "🤾", "hockey": "🏑", "glory": "🥊", "ufc": "🥊", "boksen": "🥊"}

SPORT_TAGS = {"darts": "#darts #pdc", "voetbal": "#oranje #nederlandselftal", "leeuwinnen": "#oranjeleeuwinnen #leeuwinnen",
              "handbal": "#handbal", "f1": "#f1 #formule1", "hockey": "#hockey #proleague", "schaatsen": "#schaatsen",
              "veldrijden": "#veldrijden #cyclocross", "glory": "#glory #kickboksen", "ufc": "#ufc #mma", "boksen": "#boksen #heavyweight"}


def emoji(e):
    return EMOJI.get(e.get("sport"), "▪️")


def tags(e):
    """Hashtags voor één evenement, op competitie."""
    sp, t, rnd = e.get("sport"), (e.get("tournament") or ""), (e.get("round") or "").lower()
    if sp == "clubs":
        if t == "knvb-beker" or "beker" in rnd:
            return "#knvbbeker #voetbal"
        if "champions" in rnd or "champions" in t:
            return "#championsleague #voetbal"
        if "conference" in rnd or "conference" in t:
            return "#conferenceleague #voetbal"
        if "europa" in rnd or "europa-league" in t:
            return "#europaleague #voetbal"
        if "eredivisie" in rnd or t == "eredivisie" or "speelronde" in rnd:
            return "#eredivisie #voetbal"
        return "#voetbal"
    if sp == "darts" and t == "wk-darts":
        return "#wkdarts #darts #pdc"
    if sp == "handbal" and "ek" in t:
        return "#handbal #ekhandbal"
    if sp == "handbal" and "wk" in t:
        return "#handbal #wkhandbal"
    return SPORT_TAGS.get(sp, "")


def tagline(events, extra="#sportoptv #hoelaatbegint", limit=8):
    seen = []
    for e in events:
        for x in tags(e).split():
            if x not in seen:
                seen.append(x)
    seen = seen[:limit]
    return " ".join(seen + [x for x in extra.split() if x not in seen])


def name_tags(e):
    """Hashtags van de deelnemers (landen, clubs, darters, vechters): 'Michael van Gerwen' -> #michaelvangerwen."""
    title = re.sub(r"\s*\([^)]*\)", "", e["title"])
    people = e.get("participants") or []
    if " – " in title:
        names = title.split(": ", 1)[-1].split(" – ")[:2]
        if e.get("sport") in ("boksen", "glory", "ufc"):  # titel heeft alleen achternamen
            names = [next((p for p in people if p.endswith(" " + n.strip())), n) for n in names]
    else:
        names = people[:2]
    out = []
    for n in names:
        n = unicodedata.normalize("NFKD", n.lower().translate(str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ß": "ss", "æ": "ae"})))
        n = re.sub(r"[^a-z0-9]", "", n)
        if n and not n.isdigit() and "#" + n not in out:
            out.append("#" + n)
    return out


def take_tags(e, limit=5):
    """Kijk van Ronald: max 5 (Instagram-limiet sinds dec 2025), deelnemers eerst, dan competitie en sport."""
    return " ".join(list(dict.fromkeys(["#dekijkvanronald", *name_tags(e), *tags(e).split(), "#sportoptv"]))[:limit])
