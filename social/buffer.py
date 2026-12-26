"""Reels doorzetten naar TikTok (en later YouTube Shorts / Facebook) via de Buffer-API (gratis plan, persoonlijke sleutel).

Instagram blijft via Zapier lopen (feed.xml); dit script raakt Instagram-kanalen in Buffer nooit aan.

Gebruik:
  python social/buffer.py channels          -> toon gekoppelde kanalen (test van de sleutel)
  python social/buffer.py draft [bestand]   -> zet een reel als CONCEPT in Buffer (niets wordt gepubliceerd)
  python social/buffer.py run               -> plan elke reel in die binnen 6 uur aan de beurt is (update.yml, elke 15 min)

Werking 'run': een reel (social/posts/*.mp4 + .txt + .ts) gaat naar Buffer zodra hij binnen 6 uur gepland staat én
al publiek op pages.dev staat (Buffer/TikTok halen de video op via de URL). Tijdstip = de .ts (zelfde moment als
Instagram), of over 5 minuten als dat al voorbij is (max 3 uur te laat, anders overslaan). Wat al is verstuurd staat
in data/buffer_state.json, zodat niets dubbel gaat. Gratis plan: max 10 ingeplande posts per kanaal, we plannen er
hooguit een paar tegelijk.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "social" / "posts"
STATE = ROOT / "data" / "buffer_state.json"
API = "https://api.buffer.com"
BASE = "https://hoelaatbegint.pages.dev/social/posts/"
KEY = os.environ.get("BUFFER_API_KEY", "")
# Bekende kanalen (vangnet als de kanalenvraag een 429 geeft; 16-12 liep Buffer daar vast op)
KNOWN_CHANNELS = [{"id": "6b10043e8541f09ecb1b2eef", "name": "hoelaatbegint", "service": "tiktok"}]
# 26-12-2026 (Ronald): TikTok UIT. Na 3 weken 0 weergaven op alle video's, 1 volger; Buffer-sleutel verloopt 1-1-2027
# en wordt niet vernieuwd. Weer aanzetten = {"tiktok"} + nieuwe BUFFER_API_KEY (Buffer > API Settings).
VIDEO_SERVICES = set()


def gql(query, variables=None):
    r = requests.post(API, json={"query": query, "variables": variables or {}},
                      headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}, timeout=60)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        raise RuntimeError(f"Buffer-API: {data['errors']}")
    return data["data"]


def channels():
    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    out = []
    for o in orgs:
        q = "query($id: OrganizationId!) { channels(input: {organizationId: $id}) { id name displayName service isQueuePaused } }"
        try:
            chs = gql(q, {"id": o["id"]})["channels"]
        except RuntimeError:  # oudere schema-naam voor het id-type
            chs = gql(q.replace("OrganizationId!", "String!"), {"id": o["id"]})["channels"]
        out += chs
    return out


def tiktok_caption(txt):
    """Instagram-caption omzetten naar TikTok: geen klikbare link in de bio (pas bij 1.000 volgers), dus de site
    uitschrijven; #sporttok erbij voor de TikTok-zoekfunctie; max 2200 tekens."""
    t = txt.strip()
    t = re.sub(r"(?i)link in bio", "hoelaatbegint.nl", t)
    lines = t.split("\n")
    if lines and lines[-1].startswith("#"):
        tags = lines[-1].split()
        for extra in ("#sporttok", "#sportoptv"):
            if extra not in tags:
                tags.insert(-1 if tags and tags[-1] == "#hoelaatbegint" else len(tags), extra)
        lines[-1] = " ".join(dict.fromkeys(tags))
    return "\n".join(lines)[:2200]


CREATE = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id dueAt } }
  ... on MutationError { message } } }"""


def thumb_offset(video_url):
    """Dagreel (reel-JJJJ-MM-DD.mp4): frame 0 is de omslag met de volledige tijdlijn (10-12). Andere reels: 1,5 s."""
    return 0 if re.search(r"/reel-\d{4}-\d{2}-\d{2}(-v\d+)?\.mp4$", video_url) else 1500


def create(channel, video_url, text, due=None, draft=False):
    inp = {"text": text, "channelId": channel["id"], "schedulingType": "automatic",
           "assets": [{"video": {"url": video_url, "metadata": {"thumbnailOffset": thumb_offset(video_url)}}}]}
    if draft:
        inp.update(mode="addToQueue", saveToDraft=True)
    else:
        inp.update(mode="customScheduled", dueAt=due.strftime("%Y-%m-%dT%H:%M:%S.000Z"))
    res = gql(CREATE, {"input": inp})["createPost"]
    if "post" not in res:
        raise RuntimeError(f"Buffer weigerde de post voor {channel['service']}: {res.get('message')}")
    return res["post"]["id"]


DELETE = """mutation($input: DeletePostInput!) { deletePost(input: $input) {
  ... on DeletePostSuccess { id }
  ... on VoidMutationError { message } } }"""


def delete(names):
    """Ingeplande post(s) van een foute reel uit Buffer halen (bv. buffer.yml mode 'delete reel-x.mp4'). Een al
    geplaatste TikTok blijft staan: die moet in de app verwijderd worden."""
    state = load_state()
    for name in names:
        keys = [k for k in state["sent"] if k.split("|")[0] == name and not state["sent"][k].get("deleted")]
        if not keys:
            print(f"Buffer: {name} staat niet (meer) ingepland")
        for k in keys:
            res = gql(DELETE, {"input": {"id": state["sent"][k]["post"]}})["deletePost"]
            if "id" in res:
                state["sent"][k]["deleted"] = True
                print(f"Buffer: {name} verwijderd ({k.split('|')[1]})")
            else:
                print(f"Buffer: verwijderen van {name} mislukt: {res.get('message')}")
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))


def live(url):
    try:
        r = requests.head(url, timeout=20, allow_redirects=False)
        return r.status_code == 200 and r.headers.get("content-type", "").startswith("video/")
    except requests.RequestException:
        return False


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"sent": {}}


def run():
    state = load_state()
    now = datetime.now(timezone.utc)
    until = state.get("blocked_until")
    if until and now < datetime.fromisoformat(until):
        print(f"Buffer: API-tegoed op tot {until} (429), overgeslagen")
        return
    todo = []
    for mp4 in sorted(POSTS.glob("*.mp4")):
        ts, txt = mp4.with_suffix(".ts"), mp4.with_suffix(".txt")
        if not (ts.exists() and txt.exists()):
            continue
        when = datetime.fromtimestamp(int(ts.read_text()), timezone.utc)
        done = {k.split("|")[0] for k in state["sent"]}  # bij een 2e kanaal (youtube) per kanaal checken
        if now - timedelta(hours=3) <= when <= now + timedelta(hours=6) and mp4.name not in done:
            todo.append((mp4, txt, when))
    if not todo:
        print("Buffer: niets (nieuws) in te plannen")
        return
    # Vaste kanalen i.p.v. elke run channels() (die kostte 2 API-verzoeken per 15 min en maakte op 16-12 het
    # gratis maandtegoed van 3.000 op). Nieuw kanaal: `python social/buffer.py channels` en hier toevoegen.
    chs = [c for c in KNOWN_CHANNELS if c["service"] in VIDEO_SERVICES]
    if not chs:
        print("Buffer: TikTok staat uit (VIDEO_SERVICES leeg), overgeslagen")
        return
    fails = []
    for mp4, txt, when in todo:
        url = BASE + mp4.name
        for ch in chs:
            key = f"{mp4.name}|{ch['id']}"
            if key in state["sent"]:
                continue
            if not live(url):
                print(f"Buffer: {mp4.name} staat nog niet online, volgende run opnieuw")
                break
            due = max(when, now + timedelta(minutes=5))
            text = tiktok_caption(txt.read_text()) if ch["service"] == "tiktok" else txt.read_text().strip()
            try:
                pid = create(ch, url, text, due)
                state["sent"][key] = {"post": pid, "due": due.isoformat(), "service": ch["service"]}
                print(f"Buffer: {mp4.name} -> {ch['service']} ingepland op {due:%Y-%m-%d %H:%M} UTC")
            except requests.HTTPError as ex:
                if ex.response is not None and ex.response.status_code == 429:  # Buffer-limiet: volgende run opnieuw
                    wait = int(ex.response.headers.get("Retry-After", "900") or 900)
                    if wait > 3600:  # maandtegoed op: tot de reset niets meer proberen
                        state["blocked_until"] = (now + timedelta(seconds=wait)).isoformat(timespec="minutes")
                    print(f"Buffer: {mp4.name} gaf 429 (tegoed {ex.response.headers.get('buffer-ratelimit-credits')}, "
                          f"opnieuw na {wait // 3600} uur)")
                    break
                fails.append(f"{mp4.name} -> {ch['service']}: {ex}")
            except Exception as ex:  # volgende run opnieuw; na 3 uur vervalt hij vanzelf
                fails.append(f"{mp4.name} -> {ch['service']}: {ex}")
        if state.get("blocked_until"):
            break
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    if fails:
        print("Buffer-fouten:\n" + "\n".join(fails))
        sys.exit(1)


if __name__ == "__main__":
    if not KEY:
        print("BUFFER_API_KEY ontbreekt: Buffer overgeslagen")
        sys.exit(0)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "channels":
        for c in channels():
            print(f"{c['service']:10} {c.get('displayName') or c['name']}  (id {c['id']}, wachtrij gepauzeerd: {c.get('isQueuePaused')})")
    elif cmd == "delete":
        delete(sys.argv[2:])
    elif cmd == "draft":
        mp4 = POSTS / sys.argv[2] if len(sys.argv) > 2 else sorted(POSTS.glob("reel-*.mp4"))[-1]
        for ch in channels():
            if ch["service"] in VIDEO_SERVICES:
                pid = create(ch, BASE + mp4.name, tiktok_caption(mp4.with_suffix(".txt").read_text()), draft=True)
                print(f"Concept aangemaakt voor {ch['service']}: {pid} ({mp4.name})")
    else:
        run()
