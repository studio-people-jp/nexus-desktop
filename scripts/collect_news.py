#!/usr/bin/env python3
"""Collect recent stationery and gadget headlines from public RSS feeds."""
from __future__ import annotations

import email.utils
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

JST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
MAX_ITEMS = 4
MAX_AGE = timedelta(days=7)
USER_AGENT = "NEXUS-Desktop-NewsCollector/1.0 (+https://github.com/studio-people-jp/nexus-desktop)"

# Known manufacturer-owned domains. Official status is assigned only on an exact
# domain or subdomain match; media coverage is never promoted to official.
OFFICIAL_DOMAINS = {
    "stationery": {
        "mpuni.co.jp", "pilot.co.jp", "pentel.co.jp", "zebra.co.jp",
        "tombow.com", "sailor.co.jp", "platinum-pen.co.jp", "kokuyo.com",
        "kingjim.co.jp", "midori-japan.co.jp", "lihit-lab.com",
        "maruman.co.jp", "life-st.jp",
    },
    "gadget": {
        "apple.com", "samsung.com", "google.com", "microsoft.com",
        "sony.com", "sony.jp", "fujifilm.com", "canon.jp", "canon-europe.com",
        "nikon.com", "panasonic.com", "panasonic.jp", "sharp.co.jp", "dynabook.com",
        "lenovo.com", "hp.com", "dell.com", "asus.com", "acer.com",
        "intel.com", "amd.com", "nvidia.com", "qualcomm.com",
    },
}

FEEDS = {
    "stationery": [
        ("文具のとびら", "https://www.buntobi.com/rss.xml"),
        ("Google News・文房具総合", "https://news.google.com/rss/search?q=%E6%96%87%E6%88%BF%E5%85%B7+OR+%E6%96%87%E5%85%B7+%E7%AD%86%E8%A8%98%E5%85%B7+%E6%96%B0%E8%A3%BD%E5%93%81&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・文マガ", "https://news.google.com/rss/search?q=site%3Anichima.co.jp+%E6%96%B0%E8%A3%BD%E5%93%81+OR+%E6%96%87%E5%85%B7&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・オフィスマガジン", "https://news.google.com/rss/search?q=site%3Aofmaga.com+%E6%96%B0%E8%A3%BD%E5%93%81+OR+%E6%96%87%E5%85%B7&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・みんなの文房具", "https://news.google.com/rss/search?q=site%3Abunbougu.net+%E6%96%B0%E8%A3%BD%E5%93%81+OR+%E6%96%87%E6%88%BF%E5%85%B7&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・文房具メーカー", "https://news.google.com/rss/search?q=%E4%B8%89%E8%8F%B1%E9%89%9B%E7%AD%86+OR+%E3%83%91%E3%82%A4%E3%83%AD%E3%83%83%E3%83%88+OR+%E3%82%BC%E3%83%96%E3%83%A9+OR+%E3%82%B3%E3%82%AF%E3%83%A8+%E6%96%B0%E8%A3%BD%E5%93%81&hl=ja&gl=JP&ceid=JP:ja"),
        ("note・すま。", "https://note.com/summmmmmmmmma/rss"),
        ("note・ねはん", "https://note.com/materier_god3081/rss"),
        ("note・花桜", "https://note.com/alive_loris7553/rss"),
    ],
    "gadget": [
        ("Panasonic Newsroom・個人向け商品（公式）", "https://news.panasonic.com/jp/rss/category/products-solutions/electronics.xml"),
        ("Panasonic Newsroom・新製品サービス（公式）", "https://news.panasonic.com/jp/rss/category/products-solutions/iprojects.xml"),
        ("PC Watch", "https://pc.watch.impress.co.jp/data/rss/1.0/pcw/feed.rdf"),
        ("AV Watch", "https://av.watch.impress.co.jp/data/rss/1.0/avw/feed.rdf"),
        ("ケータイ Watch", "https://k-tai.watch.impress.co.jp/data/rss/1.0/ktw/feed.rdf"),
        ("家電 Watch", "https://kaden.watch.impress.co.jp/data/rss/1.0/kdw/feed.rdf"),
        ("デジカメ Watch", "https://dc.watch.impress.co.jp/data/rss/1.0/dcw/feed.rdf"),
        ("INTERNET Watch", "https://internet.watch.impress.co.jp/data/rss/1.0/iw/feed.rdf"),
        ("Akiba PC Hotline", "https://akiba-pc.watch.impress.co.jp/data/rss/1.0/ah/feed.rdf"),
        ("Impress Watch", "https://www.watch.impress.co.jp/data/rss/1.0/ipw/feed.rdf"),
        ("ITmedia PC USER", "https://rss.itmedia.co.jp/rss/2.0/pcuser.xml"),
        ("ITmedia Mobile", "https://rss.itmedia.co.jp/rss/2.0/mobile.xml"),
        ("ITmedia NEWS", "https://rss.itmedia.co.jp/rss/2.0/news_bursts.xml"),
        ("GIZMODO JAPAN", "https://www.gizmodo.jp/feed/index.xml"),
        ("ASCII.jp デジタル", "https://ascii.jp/digital/rss.xml"),
        ("ASCII.jp iPhone/Mac", "https://ascii.jp/mac/rss.xml"),
        ("ASCII.jp 自作PC", "https://ascii.jp/pc/rss.xml"),
        ("GIGAZINE", "https://gigazine.net/news/rss_2.0/"),
        ("Google News・ガジェット", "https://news.google.com/rss/search?q=%E3%82%AC%E3%82%B8%E3%82%A7%E3%83%83%E3%83%88+OR+%E6%96%B0%E8%A3%BD%E5%93%81+%E3%82%B9%E3%83%9E%E3%83%BC%E3%83%88%E3%83%95%E3%82%A9%E3%83%B3+OR+PC&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・Apple", "https://news.google.com/rss/search?q=Apple+OR+iPhone+OR+iPad+OR+Mac+%E6%96%B0%E8%A3%BD%E5%93%81&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・スマートフォン", "https://news.google.com/rss/search?q=%E3%82%B9%E3%83%9E%E3%83%BC%E3%83%88%E3%83%95%E3%82%A9%E3%83%B3+OR+Android+OR+Galaxy+OR+Pixel+%E7%99%BA%E8%A1%A8&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・PC", "https://news.google.com/rss/search?q=PC+OR+Windows+OR+MacBook+OR+%E3%83%8E%E3%83%BC%E3%83%88PC+%E6%96%B0%E8%A3%BD%E5%93%81&hl=ja&gl=JP&ceid=JP:ja"),
        ("Google News・オーディオ", "https://news.google.com/rss/search?q=%E3%82%A4%E3%83%A4%E3%83%9B%E3%83%B3+OR+%E3%83%98%E3%83%83%E3%83%89%E3%83%9B%E3%83%B3+OR+%E3%82%B9%E3%83%94%E3%83%BC%E3%82%AB%E3%83%BC+%E6%96%B0%E8%A3%BD%E5%93%81&hl=ja&gl=JP&ceid=JP:ja"),
        ("公式・Apple Newsroom", "https://www.apple.com/jp/newsroom/rss-feed.rss"),
        ("公式・Nikon Imaging 製品情報", "https://nij.nikon.com/news/rss/products/rss2.rss"),
        ("ポールの浪漫・YouTube", "https://www.youtube.com/feeds/videos.xml?channel_id=UCYAXL87Y5YmSMgnKvLDZTAw"),
    ],
}


PANASONIC_PRODUCT_PAGE = "https://panasonic.jp/#carousel-c84e455038-item-2faa96c75c-tabpanel"
PANASONIC_PANEL_ID = "carousel-c84e455038-item-2faa96c75c-tabpanel"

class PanasonicPanelParser(HTMLParser):
    """Extract dated release cards from the official Panasonic product carousel."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_panel = False
        self.panel_depth = 0
        self.frames = []
        self.items = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
        if attrs.get("id") == PANASONIC_PANEL_ID:
            self.in_panel = True
            self.panel_depth = 1
        elif self.in_panel and tag not in void_tags:
            self.panel_depth += 1

        if self.in_panel and tag in {"li", "article"}:
            self.frames.append({"tag": tag, "parts": [], "links": []})
        elif self.in_panel and tag == "a" and attrs.get("href"):
            for frame in self.frames:
                frame["links"].append(attrs["href"])

    def handle_data(self, data):
        if self.in_panel:
            for frame in self.frames:
                frame["parts"].append(data)

    def handle_endtag(self, tag):
        if self.in_panel and tag in {"li", "article"}:
            for index in range(len(self.frames) - 1, -1, -1):
                if self.frames[index]["tag"] == tag:
                    frame = self.frames.pop(index)
                    text_value = re.sub(r"\s+", " ", " ".join(frame["parts"])).strip()
                    if text_value:
                        self.items.append((text_value, frame["links"]))
                    break
        if self.in_panel and tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.panel_depth -= 1
            if self.panel_depth <= 0:
                self.in_panel = False
                self.panel_depth = 0

def fetch_panasonic_products():
    # URL fragments are browser-side anchors and are not sent in HTTP requests.
    request = urllib.request.Request(
        "https://panasonic.jp/",
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        page = response.read(4_000_000).decode("utf-8", errors="replace")

    parser = PanasonicPanelParser()
    parser.feed(page)
    results = []
    for card_text, links in parser.items:
        date_match = re.search(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", card_text)
        if not date_match or not links:
            continue
        try:
            published = datetime(
                int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3)),
                tzinfo=JST,
            )
        except ValueError:
            continue
        link = next((urljoin("https://panasonic.jp/", href) for href in links
                     if href and not href.startswith("#")), "")
        if not link or not is_official_url("gadget", link):
            continue
        title = re.sub(r"20\d{2}年\s*\d{1,2}月\s*\d{1,2}日", "", card_text)
        title = re.sub(r"\s+", " ", title).strip()
        if not title or not GADGET_TERMS.search(title):
            continue
        results.append({
            "title": title[:180],
            "url": normalize_url(link),
            "published_dt": published,
            "publishedAt": published.date().isoformat(),
            "summary": title[:260],
            "source": "Panasonic 商品情報（公式）",
        })
    return results

STATIONERY_TERMS = re.compile(r"文具|文房具|筆記具|シャープペン|シャープペンシル|ボールペン|万年筆|ノート|手帳|インク|消しゴム|のり|はさみ|マーカー|ペンケース|新製品|新商品|発売|限定")
GADGET_TERMS = re.compile(r"スマホ|スマートフォン|タブレット|ノートPC|ノートパソコン|パソコン|PC|Mac|iPhone|iPad|Android|Windows|イヤホン|ヘッドホン|カメラ|レンズ|モニター|ディスプレイ|キーボード|マウス|充電器|モバイルバッテリー|SSD|メモリ|CPU|GPU|Wi-Fi|ルーター|テレビ|オーディオ|DAC|XR|AR|VR|ガジェット|新製品|新商品|発売|発表|予約|アップデート", re.I)

class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)
    def text(self):
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()

def clean_text(value: str) -> str:
    parser = TextOnly()
    parser.feed(html.unescape(value or ""))
    return parser.text()

def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()

def child_text(node, names):
    for child in list(node):
        if local_name(child.tag) in names:
            if child.text:
                return child.text.strip()
            href = child.attrib.get("href")
            if href:
                return href.strip()
    return ""

def parse_date(value: str):
    if not value:
        return None
    value = value.strip()
    try:
        dt = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(JST)

def is_official_url(category: str, url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(
        host == domain or host.endswith("." + domain)
        for domain in OFFICIAL_DOMAINS.get(category, set())
    )

def normalize_url(url: str) -> str:
    if not url:
        return ""
    parts = urlsplit(url.strip())
    # Remove common tracking parameters while preserving meaningful query strings.
    if parts.query:
        kept = [p for p in parts.query.split("&") if not p.lower().startswith(("utm_", "fbclid=", "gclid="))]
        query = "&".join(kept)
    else:
        query = ""
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))

def parse_feed(xml_bytes: bytes, source: str):
    root = ET.fromstring(xml_bytes)
    found = []
    for node in root.iter():
        if local_name(node.tag) not in ("item", "entry"):
            continue
        title = clean_text(child_text(node, {"title"}))
        link = child_text(node, {"link"})
        # RSS 1.0/2.0 link is text; Atom link is an href attribute.
        if not link:
            for child in list(node):
                if local_name(child.tag) == "link" and child.attrib.get("href"):
                    link = child.attrib["href"]
                    break
        summary = clean_text(child_text(node, {"description", "summary", "encoded", "content"}))
        date_value = child_text(node, {"pubdate", "date", "published", "updated", "issued"})
        published = parse_date(date_value)
        source_name = child_text(node, {"source"}) or source
        link = normalize_url(link)
        if not title or not link or not published:
            continue
        found.append({
            "title": title[:180],
            "url": link,
            "published_dt": published,
            "publishedAt": published.date().isoformat(),
            "summary": summary[:260],
            "source": clean_text(source_name)[:80],
        })
    return found

def fetch_feed(source: str, url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status}")
                return parse_feed(response.read(3_000_000), source)
        except urllib.error.HTTPError as exc:
            # Retry temporary throttling and upstream failures instead of
            # dropping the source after its first transient response.
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            retry_after = exc.headers.get("Retry-After")
            try:
                delay = min(30, max(1, int(retry_after))) if retry_after else 2 ** (attempt + 1)
            except ValueError:
                delay = 2 ** (attempt + 1)
            print(f"[retry] {source}: HTTP {exc.code}; waiting {delay}s (attempt {attempt + 1}/3)", file=sys.stderr)
            time.sleep(delay)
    raise RuntimeError(f"Failed to fetch feed after retries: {source}")

def load_existing(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("items", [])
    except (OSError, json.JSONDecodeError):
        return []

def collect(category: str):
    path = ROOT / f"{category}-news.json"
    now = datetime.now(JST)
    cutoff = now - MAX_AGE
    by_url = {}
    try:
        previous_payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous_payload = {}
    previous_items = previous_payload.get("items", [])

    for item in previous_items:
        url = normalize_url(item.get("url", ""))
        published = parse_date(item.get("publishedAt", ""))
        if url and published and cutoff <= published <= now + timedelta(days=1):
            by_url[url] = item

    sources = list(FEEDS[category])
    panasonic_entries = None
    if category == "gadget":
        try:
            panasonic_entries = fetch_panasonic_products()
            print(f"[{category}] Panasonic 商品情報（公式）: {len(panasonic_entries)} entries")
            sources.append(("__PANASONIC_ALREADY_FETCHED__", ""))
        except Exception as exc:
            print(f"[{category}] page error Panasonic 商品情報（公式）: {exc}", file=sys.stderr)

    for source, url in sources:
        if source == "__PANASONIC_ALREADY_FETCHED__":
            entries = panasonic_entries or []
        else:
            try:
                entries = fetch_feed(source, url)
                print(f"[{category}] {source}: {len(entries)} entries")
            except Exception as exc:
                print(f"[{category}] feed error {source}: {exc}", file=sys.stderr)
                continue

        for entry in entries:
            if entry["published_dt"] < cutoff or entry["published_dt"] > now + timedelta(days=1):
                continue
            matcher = STATIONERY_TERMS if category == "stationery" else GADGET_TERMS
            # These two creator feeds are intentionally curated stationery accounts;
            # retain their posts even when a title does not contain a generic keyword.
            is_curated_note = category == "stationery" and source.startswith("note・")
            if not is_curated_note and not matcher.search(entry["title"]):
                continue
            if category == "stationery" and source.startswith("Google News・文房具") and not re.search(r"文具|文房具|筆記具|シャープペン|ボールペン|万年筆|ノート|手帳|インク", entry["title"]):
                continue
            by_url[entry["url"]] = {
                "title": entry["title"],
                "brand": "",
                "publishedAt": entry["publishedAt"],
                "summary": entry["summary"] or f"{entry['source']} の新着記事。",
                "url": entry["url"],
                "category": "文房具" if category == "stationery" else "ガジェット",
                "price": "",
                "releaseDate": "",
                "sourceType": "official" if not source.startswith("Google News") and is_official_url(category, entry["url"]) else "industry_media",
            }
        time.sleep(0.25)

    items = list(by_url.values())

    def is_official(item):
        # Explicit labels only: do not mistake a media article that mentions
        # a manufacturer's announcement for the manufacturer's own source.
        source_type = str(item.get("sourceType", "")).lower()
        return (
            item.get("isOfficial") is True
            or source_type in {"official", "official_release", "manufacturer_official"}
        )

    # Group by publication date first, then prioritize official sources
    # within each date: newest day official -> newest day media -> prior day.
    items.sort(
        key=lambda item: (
            item.get("publishedAt", ""),
            1 if is_official(item) else 0,
            item.get("title", ""),
        ),
        reverse=True,
    )
    final_items = items[:MAX_ITEMS]
    # Keep the displayed update time stable when polling finds no new content.
    changed = final_items != previous_items
    payload = {
        # updatedAt is the time the displayed news content last changed.
        "updatedAt": now.isoformat(timespec="seconds") if changed or not previous_payload.get("updatedAt") else previous_payload["updatedAt"],
        # checkedAt is refreshed on every successful collection run.
        "checkedAt": now.isoformat(timespec="seconds"),
        "items": final_items,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[{category}] saved {len(payload['items'])} items to {path.name}")

def main():
    collect("stationery")
    collect("gadget")

if __name__ == "__main__":
    main()
