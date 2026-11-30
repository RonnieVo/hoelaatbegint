"""Maandelijkse controle van de zenderinformatie (data/broadcasters.json: watch/rights/free_a).

Eén Claude-aanroep met web search (max. 8 zoekopdrachten, een paar cent per maand). Klopt de informatie van een zender
nog, dan schuift de controledatum ('checked') op. Is er twijfel of iets veranderd (bv. F1 van Viaplay naar Videoland),
dan blijft de datum staan, komt het in data/rights_check.json en gaat er een mail uit, zodat Claude het bij het
volgende onderhoud aanpast. Draait via weekly.yml op de eerste maandag van de maand.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
BF = ROOT / "data" / "broadcasters.json"
OUT = ROOT / "data" / "rights_check.json"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")


def main():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        print("Geen ANTHROPIC_API_KEY; overgeslagen.")
        return
    if datetime.now(timezone.utc).day > 7 and not os.environ.get("RIGHTS_FORCE"):
        print("Niet de eerste week van de maand; overgeslagen.")
        return
    b = json.loads(BF.read_text(encoding="utf-8"))
    claims = {k: {"naam": v["name"], "rechten": v.get("rights"), "zo_kijk_je": v.get("watch"), "gratis": v.get("free_a")}
              for k, v in b.items() if isinstance(v, dict) and v.get("watch")}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompt = (
        f"Datum vandaag: {today}. Controleer voor de Nederlandse markt of deze informatie over sportzenders nog klopt "
        f"(uitzendrechten, gratis of betaald, hoe je kijkt):\n{json.dumps(claims, ensure_ascii=False, indent=1)}\n\n"
        "Zoek op het web bij officiële bronnen (de zender zelf, tv-aanbieders) en betrouwbare media. Let vooral op wijzigingen "
        "zoals rechten die naar een andere zender gaan, een dienst die stopt of van naam verandert, of iets dat niet meer gratis is. "
        "Antwoord ALLEEN met JSON: {\"<zender-key>\": {\"klopt\": true/false, \"wijziging\": \"<kort, alleen als klopt=false>\", "
        "\"bron\": \"<url>\"}, ...} voor elke zender-key hierboven."
    )
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=300, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": MODEL, "max_tokens": 2500,
              "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}],
              "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    text = "".join(x.get("text", "") for x in r.json()["content"] if x.get("type") == "text")
    m = re.search(r"\{[\s\S]*\}", text)
    res = json.loads(m.group(0)) if m else {}
    issues = {}
    for k, v in res.items():
        if k not in claims or not isinstance(v, dict):
            continue
        if v.get("klopt") is True:
            b[k]["checked"] = today
        else:
            issues[k] = v
    BF.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    OUT.write_text(json.dumps({"checked": today, "issues": issues}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Zenders gecontroleerd: {len(res)}, twijfel: {list(issues)}")
    if issues:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from notify import send_mail
            send_mail("hoelaatbegint.nl: zenderinformatie mogelijk verouderd",
                      "De maandelijkse controle vond mogelijke wijzigingen. Claude past dit aan bij het volgende onderhoud.\n\n"
                      + json.dumps(issues, ensure_ascii=False, indent=1))
        except Exception as ex:  # mail is een extraatje
            print("Mail mislukt:", ex)


if __name__ == "__main__":
    main()
