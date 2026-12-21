#!/usr/bin/env python3
"""Refresh NEXUS hololive schedule data from the official Holodule page."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "schedule.json"
SOURCE_URL = "https://schedule.hololive.tv/"
JST = ZoneInfo("Asia/Tokyo")
TIME_RE = re.compile(r"(?<!\d)([0-2]?\d):([0-5]\d)(?!\d)")
VIDEO_ID_RE = re.compile(r'(?:v=|youtu\\.be/)([A-Za-z0-9_-]{11})')

def extract_video_id(url: str) -> str | None:
    match = VIDEO_ID_RE.search(url)
    return match.group(1) if match else None

def get_youtube_video_details(video_ids: list[str]) -> dict[str, dict]:
    import os
    api_key = os.environ.get('YOUTUBE_API_KEY', '').strip()
    if not api_key:
        print('YOUTUBE_API_KEY is not configured; using Holodule-only status.')
        return {}
    details: dict[str, dict] = {}
    unique_ids = list(dict.fromkeys(video_ids))
    for offset in range(0, len(unique_ids), 50):
        batch = unique_ids[offset:offset + 50]
        params = {'part': 'snippet,liveStreamingDetails', 'id': ','.join(batch), 'key': api_key, 'fields': 'items(id,snippet(title,channelTitle,channelId,liveBroadcastContent),liveStreamingDetails(actualStartTime,scheduledStartTime,actualEndTime))'}
        endpoint = 'https://www.googleapis.com/youtube/v3/videos?' + urlencode(params)
        payload = json.loads(fetch(endpoint, timeout=20))
        for video in payload.get('items', []):
            details[video['id']] = video
    print(f'YouTube Data API: checked {len(unique_ids)} videos; received {len(details)} records.')
    return details



class ScheduleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.current = None
        self.items = []
        self.div_depth = 0
        self.date_capture_depth = None
        self.date_buffer = []
        self.current_month_day = None
        # Keep ancestor classes as well as the anchor's own class. Holodule
        # marks live cards on a surrounding element, not necessarily the link.
        self.tag_stack = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        tag_name = tag.lower()
        self.tag_stack.append((tag_name, attrs.get("class", ""), attrs))

        if tag_name == "div":
            self.div_depth += 1
            classes = set(attrs.get("class", "").split())
            if {"holodule", "navbar-text"}.issubset(classes):
                self.date_capture_depth = self.div_depth
                self.date_buffer = []

        if tag_name != "a":
            return
        href = attrs.get("href", "")
        host = urlparse(href).netloc.lower()
        if "youtube.com" not in host and "youtu.be" not in host:
            return
        inherited_classes = " ".join(
            class_name for _, class_name, _ in self.tag_stack if class_name
        )
        inherited_attributes = [attributes for _, _, attributes in self.tag_stack]
        self.current = {
            "url": href,
            "text": [],
            "title_hint": attrs.get("title") or attrs.get("aria-label") or "",
            "classes": inherited_classes,
            "attributes": inherited_attributes,
            "month_day": self.current_month_day,
        }

    def handle_data(self, data):
        if self.date_capture_depth is not None:
            self.date_buffer.append(data)
        if self.current is not None:
            self.current["text"].append(data)

    def handle_endtag(self, tag):
        tag_name = tag.lower()
        if tag_name == "a" and self.current is not None:
            self.items.append(self.current)
            self.current = None

        if tag_name == "div":
            if self.date_capture_depth == self.div_depth:
                match = re.search(r"([0-9]{1,2})/([0-9]{1,2})", " ".join(self.date_buffer))
                if match:
                    self.current_month_day = (int(match.group(1)), int(match.group(2)))
                self.date_capture_depth = None
                self.date_buffer = []
            self.div_depth = max(0, self.div_depth - 1)

        # HTMLParser does not build a DOM; unwind through the matching tag
        # so nested card/list wrappers cannot leave stale classes behind.
        for index in range(len(self.tag_stack) - 1, -1, -1):
            if self.tag_stack[index][0] == tag_name:
                del self.tag_stack[index:]
                break


def fetch(url: str, timeout: int = 25) -> str:
    request = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; NEXUS-Desktop/1.0)"},
    )
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def get_video_title(video_url: str) -> str | None:
    # Prefer YouTube oEmbed, then fall back to the watch page metadata.
    endpoint = "https://www.youtube.com/oembed?format=json&url=" + quote(video_url, safe="")
    try:
        data = json.loads(fetch(endpoint, timeout=12))
        title = str(data.get("title", "")).strip()
        if title:
            return title
    except Exception as error:
        print(f"oEmbed title lookup failed for {video_url}: {type(error).__name__}")

    try:
        html = fetch(video_url, timeout=15)
        patterns = (
            r"""<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)""",
            r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:title["']""",
            r"""<meta[^>]+name=["']title["'][^>]+content=["']([^"']+)""",
            r"""<title>(.*?)</title>""",
        )
        for pattern in patterns:
            match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
            if match:
                title = match.group(1).strip()
                title = re.sub(r"\\s*-\\s*YouTube$", "", title)
                title = title.replace("\\u0026", "&")
                if title:
                    return title
    except Exception as error:
        print(f"YouTube page title lookup failed for {video_url}: {type(error).__name__}")
    return None


def resolve_schedule_date(month_day: tuple[int, int], today: date) -> date:
    month, day = month_day
    year = today.year
    # Holodule shows the current and following dates, including year boundaries.
    if month < today.month and today.month - month > 6:
        year += 1
    elif month > today.month and month - today.month > 6:
        year -= 1
    return date(year, month, day)


def main() -> None:
    previous = {}
    if OUTPUT.exists():
        try:
            old = json.loads(OUTPUT.read_text(encoding="utf-8"))
            previous = {
                item.get("url"): item.get("title")
                for item in old.get("streams", [])
                if item.get("url") and item.get("title") and item.get("title") != "配信予定"
            }
        except (OSError, json.JSONDecodeError, AttributeError):
            previous = {}

    html = fetch(SOURCE_URL)
    parser = ScheduleParser()
    parser.feed(html)

    now = datetime.now(JST)
    today = now.date()
    streams = []
    seen = set()
    parsed_count = 0
    skipped_past = 0
    video_ids = [extract_video_id(item['url']) for item in parser.items]
    youtube_details = get_youtube_video_details([value for value in video_ids if value])

    for item in parser.items:
        text = " ".join(" ".join(item["text"]).split())
        match = TIME_RE.search(text)
        if not match:
            continue

        hour, minute = int(match.group(1)), int(match.group(2))
        if hour > 23:
            continue
        parsed_count += 1
        month_day = item.get("month_day")
        if month_day is None:
            raise RuntimeError(
                "A YouTube schedule entry had no Holodule date heading; refusing to guess its date."
            )
        stream_date = resolve_schedule_date(month_day, today)

        talent = (text[:match.start()] + text[match.end():]).strip(" -–—|")
        if not talent:
            continue
        url = item["url"]
        if url in seen:
            continue
        seen.add(url)

        starts_at = datetime(
            stream_date.year, stream_date.month, stream_date.day,
            hour, minute, tzinfo=JST
        )

        # YouTube Data API is authoritative for live state; Holodule supplies schedule entries.
        video_id = extract_video_id(url)
        video = youtube_details.get(video_id, {}) if video_id else {}
        snippet = video.get('snippet', {})
        live_details = video.get('liveStreamingDetails', {})
        class_text = item.get('classes', '').lower()
        status_values = [str(a.get('stream-status', '')).strip().lower() for a in item.get('attributes', [])]
        status_values.extend(str(a.get('data-status', '')).strip().lower() for a in item.get('attributes', []))
        youtube_live = snippet.get('liveBroadcastContent') == 'live'
        if live_details.get('actualStartTime') and not live_details.get('actualEndTime'):
            youtube_live = True
        live = youtube_live or any(value == 'live' for value in status_values) or any(token in class_text for token in ('live', 'on-air', 'onair'))
        if starts_at <= now and not live:
            skipped_past += 1
            continue
        streams.append({
            'start': f'{hour:02d}:{minute:02d}',
            'date': stream_date.isoformat(),
            'startsAt': live_details.get('actualStartTime') or starts_at.isoformat(),
            'title': snippet.get('title') or item.get('title_hint') or previous.get(url) or '',
            'talent': talent,
            'live': live,
            'broadcastState': snippet.get('liveBroadcastContent', ''),
            'channelId': snippet.get('channelId', ''),
            'url': url,
        })

    # Avoid publishing an empty schedule if the source markup unexpectedly changes.
    if parser.items and parsed_count == 0:
        raise RuntimeError(
            f"Found {len(parser.items)} YouTube links but could not parse any schedule times."
        )
    if parser.items and parser.current_month_day is None and not any(
        item.get("month_day") for item in parser.items
    ):
        raise RuntimeError("Could not find any Holodule date headings; refusing to publish guessed dates.")

    # Enrich only upcoming videos; titles are retained between refreshes.
    pending = [s for s in streams if not s["title"]]
    title_success = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(get_video_title, s["url"]): s for s in pending}
        for future in as_completed(futures):
            title = future.result()
            if title:
                futures[future]["title"] = title
                title_success += 1
    print(f"Retrieved {title_success}/{len(pending)} YouTube titles.")

    for stream in streams:
        if not stream["title"]:
            stream["title"] = "配信予定"

    streams.sort(key=lambda item: item["startsAt"])
    payload = {
        "updatedAt": datetime.now(JST).isoformat(),
        "source": SOURCE_URL,
        "streams": streams,
    }
    OUTPUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Found {len(parser.items)} YouTube links; parsed {parsed_count} times; "
        f"excluded {skipped_past} past streams; saved {len(streams)} upcoming/live streams; "
        f"kept {sum(1 for stream in streams if stream['live'])} live streams."
    )


if __name__ == "__main__":
    main()
