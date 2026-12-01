"""Fetches headlines (RSS) and videos (YouTube channel feeds) and saves them to news.json.
Edit FEEDS and VIDEO_CHANNELS below to add, remove or change sources."""
import json, re, html, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

FEEDS = {
    "NBA": [("CBS Sports", "https://www.cbssports.com/rss/headlines/nba/"),
            ("The Athletic", "https://www.nytimes.com/athletic/rss/nba/")],
    "Soccer": [("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
               ("CBS Sports", "https://www.cbssports.com/rss/headlines/soccer/")],
    "NFL": [("CBS Sports", "https://www.cbssports.com/rss/headlines/nfl/"),
            ("The Athletic", "https://www.nytimes.com/athletic/rss/nfl/")],
    "College Football": [("CBS Sports", "https://www.cbssports.com/rss/headlines/college-football/"),
                         ("The Athletic", "https://www.nytimes.com/athletic/rss/college-football/")],
}
# (sport, name shown on site, channel ID starting with UC, or a @handle that is looked up automatically)
VIDEO_CHANNELS = [
    ("NBA", "NBA", "UCWJ2lWNubArHWmf3FIHbfcQ"),
    ("NFL", "NFL", "UCDVYQ4Zhbm3S2dlz7P1GBDg"),
    ("Soccer", "Premier League", "@premierleague"),
    ("College Football", "ESPN College Football", "@espncfb"),
]
PER_SPORT = 8
PER_CHANNEL = 4
UA = {"User-Agent": "Mozilla/5.0 (SportsNewsWatch bot)"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()

def clean(text, limit=180):
    text = html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"

def when(s):
    try:
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.fromtimestamp(0, timezone.utc)

def parse_videos(xml_bytes, sport, name):
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    out = []
    for e in ET.fromstring(xml_bytes).findall("a:entry", ns)[:PER_CHANNEL]:
        vid = e.findtext("yt:videoId", namespaces=ns) or ""
        title = e.findtext("a:title", namespaces=ns)
        if re.fullmatch(r"[\w-]{11}", vid) and title:
            out.append({"sport": sport, "channel": name, "id": vid, "title": clean(title, 120),
                        "published": e.findtext("a:published", namespaces=ns) or ""})
    return out

def channel_id(value):
    if not value.startswith("@"):
        return value
    page = get("https://www.youtube.com/" + value).decode("utf-8", "ignore")
    m = re.search(r"channel_id=(UC[\w-]{22})", page) or re.search(r'"externalId":"(UC[\w-]{22})"', page)
    if not m:
        raise ValueError("channel ID not found for " + value)
    return m.group(1)

if __name__ == "__main__":
    items = []
    for sport, sources in FEEDS.items():
        found = []
        for name, url in sources:
            try:
                root = ET.fromstring(get(url))
                for it in root.iter("item"):
                    title, link = it.findtext("title"), it.findtext("link")
                    if title and link:
                        d = when(it.findtext("pubDate"))
                        found.append({"sport": sport, "title": clean(title, 140), "link": link.strip(),
                                      "source": name, "summary": clean(it.findtext("description")),
                                      "published": d.isoformat(), "_d": d})
            except Exception as e:
                print(f"Skipped {name} ({sport}): {e}")
                continue
        found.sort(key=lambda x: x["_d"], reverse=True)
        seen, unique = set(), []
        for f in found:
            key = f["title"].lower()
            if key not in seen and f["link"] not in seen:
                seen.add(key); seen.add(f["link"]); unique.append(f)
        items += unique[:PER_SPORT]
    items.sort(key=lambda x: x["_d"], reverse=True)
    for i in items:
        del i["_d"]

    videos = []
    for sport, name, value in VIDEO_CHANNELS:
        try:
            cid = channel_id(value)
            videos += parse_videos(get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid), sport, name)
        except Exception as e:
            print(f"Skipped videos from {name}: {e}")

    try:
        old = json.load(open("news.json", encoding="utf-8"))
    except Exception:
        old = {}
    if not items:
        items = old.get("items", [])
    if not videos:
        videos = old.get("videos", [])  # keep the old videos if every channel failed
    if items or videos:
        with open("news.json", "w", encoding="utf-8") as f:
            json.dump({"updated": datetime.now(timezone.utc).isoformat(), "items": items, "videos": videos},
                      f, ensure_ascii=False, indent=1)
        print(f"Saved {len(items)} headlines and {len(videos)} videos.")
    else:
        print("Nothing fetched; news.json left unchanged.")
