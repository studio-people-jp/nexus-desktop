#!/usr/bin/env python3
"""Refresh NEXUS hololive schedule data from the official Holodule page."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
import time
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
VIDEO_ID_RE = re.compile(r'(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})')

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
    previous_live_urls = set()
    if OUTPUT.exists():
        try:
            old = json.loads(OUTPUT.read_text(encoding="utf-8"))
            old_streams = old.get("streams", [])
            previous = {
                item.get("url"): item.get("title")
                for item in old_streams
                if item.get("url") and item.get("title") and item.get("title") != "配信予定"
            }
            previous_live_urls = {
                item.get("url") for item in old_streams
                if item.get("url") and item.get("live")
            }
        except (OSError, json.JSONDecodeError, AttributeError):
            previous = {}
            previous_live_urls = set()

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

    # A previously-live broadcast that now reports "none" is only an end
    # candidate. Confirm it with a second API read after 60 seconds. If the
    # follow-up read fails or omits the video, retain the last known live row
    # as uncertain rather than incorrectly marking it offline.
    end_candidate_ids = set()
    for item in parser.items:
        url = item["url"]
        video_id = extract_video_id(url)
        video = youtube_details.get(video_id, {}) if video_id else {}
        snippet = video.get("snippet", {})
        live_details = video.get("liveStreamingDetails", {})
        class_text = item.get("classes", "").lower()
        attributes = item.get("attributes", [])
        status_values = [
            str(a.get("stream-status", "")).strip().lower()
            for a in attributes
        ] + [
            str(a.get("data-status", "")).strip().lower()
            for a in attributes
        ]
        holodule_live = (
            any(value == "live" for value in status_values)
            or any(token in class_text for token in ("live", "on-air", "onair"))
        )
        if (
            url in previous_live_urls
            and video_id
            and video_id in youtube_details
            and snippet.get("liveBroadcastContent") == "none"
            and not live_details.get("actualEndTime")
            and not holodule_live
        ):
            end_candidate_ids.add(video_id)

    followup_details = {}
    if end_candidate_ids:
        print(f"Confirming {len(end_candidate_ids)} possible stream endings after 60 seconds.")
        time.sleep(60)
        try:
            followup_details = get_youtube_video_details(sorted(end_candidate_ids))
        except Exception as error:
            print(f"End confirmation unavailable; retaining previous live state: {type(error).__name__}")
        youtube_details.update(followup_details)

    confirmed_end_ids = {
        video_id
        for video_id, video in followup_details.items()
        if video.get("liveStreamingDetails", {}).get("actualEndTime")
        or video.get("snippet", {}).get("liveBroadcastContent") == "none"
    }
    uncertain_end_ids = end_candidate_ids - confirmed_end_ids
    # A follow-up that reports live again cancels the end candidate.
    uncertain_end_ids = {
        video_id for video_id in uncertain_end_ids
        if video_id not in followup_details
        or followup_details[video_id].get("snippet", {}).get("liveBroadcastContent") != "live"
    }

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
        youtube_live = snippet.get("liveBroadcastContent") == "live"
        if live_details.get("actualStartTime") and not live_details.get("actualEndTime"):
            youtube_live = True

        holodule_live = (
            any(value == "live" for value in status_values)
            or any(token in class_text for token in ("live", "on-air", "onair"))
        )
        api_record_missing = bool(
            video_id and url in previous_live_urls and video_id not in youtube_details
        )
        end_uncertain = bool(video_id and video_id in uncertain_end_ids)
        # actualEndTime and a repeated "none" response are authoritative end
        # signals. API failures/missing records preserve the last live state.
        confirmed_ended = bool(
            live_details.get("actualEndTime")
            or (video_id and video_id in confirmed_end_ids)
        )
        live = not confirmed_ended and (
            youtube_live or holodule_live or api_record_missing or end_uncertain
        )
        availability = (
            "end_pending" if end_uncertain
            else "unknown" if api_record_missing
            else "live" if live
            else "upcoming" if starts_at > now
            else "offline"
        )
        if starts_at <= now and not live:
            skipped_past += 1
            continue
        streams.append({
            'start': f'{hour:02d}:{minute:02d}',
            'date': stream_date.isoformat(),
            'startsAt': live_details.get('actualStartTime') or starts_at.isoformat(),
            'title': snippet.get('title') or item.get('title_hint') or previous.get(url) or '',
            'talent': talent,
            "live": live,
            "availability": availability,
            "status": availability,
            "broadcastState": snippet.get("liveBroadcastContent", ""),
            "actualEndTime": live_details.get("actualEndTime"),
            "checkedAt": datetime.now(JST).isoformat(),
            "channelId": snippet.get("channelId", ""),
            "url": url,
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
        "checkedAt": datetime.now(JST).isoformat(),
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
