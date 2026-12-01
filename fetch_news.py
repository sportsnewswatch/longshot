"""Fetches headlines from RSS feeds and saves them to news.json.
Edit FEEDS below to add, remove or change sources."""
import json, re, html, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

FEEDS = {
    "NBA": [("ESPN", "https://www.espn.com/espn/rss/nba/news")],
    "Soccer": [("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
               ("ESPN", "https://www.espn.com/espn/rss/soccer/news")],
    "NFL": [("ESPN", "https://www.espn.com/espn/rss/nfl/news")],
    "College Football": [("ESPN", "https://www.espn.com/espn/rss/ncf/news")],
}
PER_SPORT = 8

def clean(text, limit=180):
    text = html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"

def when(s):
    try:
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.fromtimestamp(0, timezone.utc)

items = []
for sport, sources in FEEDS.items():
    found = []
    for name, url in sources:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Longshot news bot)"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
            for it in root.iter("item"):
                title, link = it.findtext("title"), it.findtext("link")
                if title and link:
                    d = when(it.findtext("pubDate"))
                    found.append({"sport": sport, "title": clean(title, 140), "link": link.strip(),
                                  "source": name, "summary": clean(it.findtext("description")),
                                  "published": d.isoformat(), "_d": d})
        except Exception as e:
            print(f"Skipped {name} ({sport}): {e}")
    found.sort(key=lambda x: x["_d"], reverse=True)
    items += found[:PER_SPORT]

items.sort(key=lambda x: x["_d"], reverse=True)
for i in items:
    del i["_d"]

if items:  # keep the old file if every feed failed
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(), "items": items}, f, ensure_ascii=False, indent=1)
    print(f"Saved {len(items)} headlines.")
else:
    print("No headlines fetched; news.json left unchanged.")
