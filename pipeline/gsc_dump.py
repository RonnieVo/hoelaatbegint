"""Haalt Search Console-data op voor een analyse (handmatig, via gsc-dump.yml). Schrijft gsc_dump.json (artifact, niet in git)."""
import json
import os
import sys
from datetime import date, timedelta

from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

SITE = "sc-domain:hoelaatbegint.nl"
BASE = "https://hoelaatbegint.nl"
creds = service_account.Credentials.from_service_account_info(
    json.loads(os.environ["GSC_SERVICE_ACCOUNT_JSON"]), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
s = AuthorizedSession(creds)
Q = f"https://www.googleapis.com/webmasters/v3/sites/{SITE.replace(':', '%3A')}/searchAnalytics/query"
start, end = "2026-11-20", str(date.today())
A, B = ("2026-11-26", "2026-11-30"), ("2026-12-01", str(date.today()))
out = {"meta": {"start": start, "end": end, "A": A, "B": B}}


def q(dims, s0=start, e0=end, limit=1000, **extra):
    body = {"startDate": s0, "endDate": e0, "dimensions": dims, "rowLimit": limit, "dataState": "all", **extra}
    r = s.post(Q, json=body)
    if r.status_code != 200:
        return {"error": r.status_code, "text": r.text[:300]}
    return r.json().get("rows", [])


out["by_date"] = q(["date"])
out["by_date_final"] = q(["date"], dataState="final") if False else None
for name, (s0, e0) in {"A": A, "B": B}.items():
    out[f"query_{name}"] = q(["query"], s0, e0, 2000)
    out[f"page_{name}"] = q(["page"], s0, e0, 500)
    out[f"device_{name}"] = q(["device"], s0, e0)
    out[f"country_{name}"] = q(["country"], s0, e0, 20)
out["query_page"] = q(["query", "page"], limit=5000)
out["date_page"] = q(["date", "page"], limit=5000)
out["date_query"] = q(["date", "query"], limit=5000)
out["appearance"] = q(["searchAppearance"])
out["date_device"] = q(["date", "device"])

r = s.get(f"https://www.googleapis.com/webmasters/v3/sites/{SITE.replace(':', '%3A')}/sitemaps")
out["sitemaps"] = r.json() if r.status_code == 200 else {"error": r.status_code, "text": r.text[:300]}

urls = ["/", "/vandaag/", "/formule-1/", "/wk-darts/", "/darts/vandaag/", "/ajax/", "/psv/", "/feyenoord/", "/schaatsen/",
        "/ek-handbal-vrouwen/", "/oranje-leeuwinnen/", "/nederlands-elftal/", "/eredivisie/", "/knvb-beker/", "/veldrijden/op-tv/",
        "/schaatsen/op-tv/", "/formule-1/op-tv/", "/darts/kevin-doets/", "/darts/michael-van-gerwen/", "/rico-verhoeven/",
        "/espn-programma-vandaag/", "/ziggo-sport-programma/", "/sportkalender-2027/", "/formule-1-kijken/", "/az/", "/sc-cambuur/"]
insp = {}
for u in urls:
    r = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
               json={"inspectionUrl": BASE + u, "siteUrl": SITE, "languageCode": "nl"})
    insp[u] = r.json().get("inspectionResult", {}).get("indexStatusResult") if r.status_code == 200 else {"error": r.status_code, "text": r.text[:200]}
out["inspection"] = insp
json.dump(out, open("gsc_dump.json", "w"), ensure_ascii=False)
print({k: (len(v) if isinstance(v, list) else type(v).__name__) for k, v in out.items()})
