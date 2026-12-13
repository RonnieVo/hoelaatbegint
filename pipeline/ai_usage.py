"""Houdt per dag bij wat de AI-aanroepen kosten (data/ai_usage.json), zodat we het budget (~€30/maand) kunnen volgen.

Prijzen Claude Sonnet 5.5 (standaard, na de introductieprijs t/m 31-8-2026): $3 per miljoen input-tokens,
$15 per miljoen output-tokens, cache-lezen 10% van input, web search $10 per 1.000 zoekopdrachten.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "data" / "ai_usage.json"
IN, OUT, SEARCH = 3 / 1e6, 15 / 1e6, 0.01
# Haiku (aangenomen $1/$5 per MTok, zoals Haiku 4.5); onbekend model = Sonnet-prijs (voorzichtig)
PRICES = {"haiku": (1 / 1e6, 5 / 1e6)}


def log(resp, label, model=""):
    """resp = de JSON van /v1/messages. Fouten hier mogen de pipeline nooit stoppen."""
    try:
        u = resp.get("usage") or {}
        inp = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) * 1.25 + u.get("cache_read_input_tokens", 0) * 0.1
        out = u.get("output_tokens", 0)
        srch = (u.get("server_tool_use") or {}).get("web_search_requests", 0)
        pin, pout = next((v for k, v in PRICES.items() if k in (model or resp.get("model", ""))), (IN, OUT))
        usd = inp * pin + out * pout + srch * SEARCH
        data = json.loads(FILE.read_text()) if FILE.exists() else {}
        day = data.setdefault(datetime.now(timezone.utc).strftime("%Y-%m-%d"), {})
        row = day.setdefault(label, {"calls": 0, "in": 0, "out": 0, "searches": 0, "usd": 0.0})
        row["calls"] += 1
        row["in"] += int(inp)
        row["out"] += out
        row["searches"] += srch
        row["usd"] = round(row["usd"] + usd, 4)
        keep = sorted(data)[-120:]  # 4 maanden bewaren
        FILE.write_text(json.dumps({k: data[k] for k in keep}, indent=1))
    except Exception as ex:
        print(f"  ai_usage: niet gelogd ({ex!r})")
