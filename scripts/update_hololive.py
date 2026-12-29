#!/usr/bin/env python3
"""Refresh NEXUS hololive schedule data from the official Holodule page.

YouTube checks are deliberately incremental:
- Previously live / end-pending streams are checked every run.
- Streams scheduled from 30 minutes ago through 60 minutes ahead are checked
  every run.
- Exactly one remaining upcoming stream is checked per 5-minute time slot,
  selected deterministically so failed or delayed runs do not need a cursor file.

A possible stream ending is held as end_pending and checked again on the next
workflow run. Confirmed endings are omitted from schedule.json.
"""

from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time as datetime_time, timedelta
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
VIDEO_ID_RE = re.compile(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})")
PRIORITY_BEFORE_MINUTES = 30
PRIORITY_AFTER_MINUTES = 60
ROTATION_SECONDS = 5 * 60


def extract_video_id(url: str) -> str | None:
    match = VIDEO_ID_RE.search(url)
    return match.group(1) if match else None


def fetch(url: str, timeout: int = 25) -> str:
    request = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; NEXUS-Desktop/1.0)"},
    )
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def get_youtube_video_details(video_ids: list[str]) -> dict[str, dict]:
    """Fetch selected videos in batches; retain successful batches on API errors."""
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        print("YOUTUBE_API_KEY is not configured; using cached / Holodule status.")
        return {}

    details: dict[str, dict] = {}
    unique_ids = list(dict.fromkeys(video_ids))
    for offset in range(0, len(unique_ids), 50):
        batch = unique_ids[offset:offset + 50]
        params = {
            "part": "snippet,liveStreamingDetails",
            "id": ",".join(batch),
            "key": api_key,
            "fields": (
                "items(id,snippet(title,channelTitle,channelId,liveBroadcastContent),"
                "liveStreamingDetails(actualStartTime,scheduledStartTime,actualEndTime))"
            ),
        }
        endpoint = "https://www.googleapis.com/youtube/v3/videos?" + urlencode(params)
        try:
            payload = json.loads(fetch(endpoint, timeout=20))
        except Exception as error:
            print(
                f"YouTube Data API batch {offset // 50 + 1} failed; "
                f"preserving cached status: {type(error).__name__}"
            )
            continue
        for video in payload.get("items", []):
            details[video["id"]] = video

    print(f"YouTube Data API: requested {len(unique_ids)} videos; received {len(details)} records.")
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

        for index in range(len(self.tag_stack) - 1, -1, -1):
            if self.tag_stack[index][0] == tag_name:
                del self.tag_stack[index:]
                break


def get_video_title(video_url: str) -> str | None:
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
                title = re.sub(r"\s*-\s*YouTube$", "", title)
                title = title.replace("\\u0026", "&")
                if title:
                    return title
    except Exception as error:
        print(f"YouTube page title lookup failed for {video_url}: {type(error).__name__}")
    return None


def resolve_schedule_date(month_day: tuple[int, int], today: date) -> date:
    month, day = month_day
    year = today.year
    if month < today.month and today.month - month > 6:
        year += 1
    elif month > today.month and month - today.month > 6:
        year -= 1
    return date(year, month, day)


def parse_scheduled_start(stream: dict) -> datetime | None:
    """Return the Holodule scheduled start, not YouTube's actual start time."""
    try:
        scheduled_date = date.fromisoformat(str(stream["date"]))
        scheduled_time = datetime_time.fromisoformat(str(stream["start"]))
        return datetime.combine(scheduled_date, scheduled_time, tzinfo=JST)
    except (KeyError, TypeError, ValueError):
        value = stream.get("startsAt")
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return parsed.astimezone(JST) if parsed.tzinfo else parsed.replace(tzinfo=JST)
        except ValueError:
            return None


def is_expired_unarchived_stream(stream: dict, now: datetime) -> bool:
    """Expire archive-less streams after a conservative 12-hour safety window."""
    title = str(stream.get("title") or "").casefold()
    if "アーカイブなし" not in title and "unarchived" not in title:
        return False
    scheduled_start = parse_scheduled_start(stream)
    if scheduled_start is None:
        return False
    return now - scheduled_start > timedelta(hours=12)


def is_priority_stream(stream: dict, now: datetime) -> bool:
    if stream.get("live") or stream.get("availability") == "end_pending":
        return True
    if stream.get("_holodule_live"):
        return True
    scheduled_start = parse_scheduled_start(stream)
    if scheduled_start is None:
        return False
    return (
        now - timedelta(minutes=PRIORITY_BEFORE_MINUTES)
        <= scheduled_start
        <= now + timedelta(minutes=PRIORITY_AFTER_MINUTES)
    )


def select_video_urls(streams: list[dict], now: datetime) -> set[str]:
    """Select every priority stream plus one deterministic low-priority stream."""
    priority = [stream for stream in streams if is_priority_stream(stream, now)]
    low_priority = [
        stream for stream in streams
        if not is_priority_stream(stream, now)
    ]
    selected = {stream["url"] for stream in priority if stream.get("url")}

    low_priority.sort(
        key=lambda stream: (
            parse_scheduled_start(stream) or datetime.max.replace(tzinfo=JST),
            stream.get("url", ""),
        )
    )
    if low_priority:
        slot = int(now.timestamp() // ROTATION_SECONDS)
        selected_stream = low_priority[slot % len(low_priority)]
        if selected_stream.get("url"):
            selected.add(selected_stream["url"])
    return selected


def indicates_holodule_live(item: dict) -> bool:
    class_text = str(item.get("classes", "")).lower()
    attributes = item.get("attributes", [])
    status_values = [
        str(attribute.get(key, "")).strip().lower()
        for attribute in attributes
        for key in ("stream-status", "data-status")
    ]
    return (
        any(value == "live" for value in status_values)
        or any(token in class_text for token in ("live", "on-air", "onair"))
    )


def merge_stream_status(
    candidate: dict,
    previous: dict | None,
    video: dict | None,
    now: datetime,
    checked_at: str,
) -> dict | None:
    """Merge one candidate with API data; return None only for confirmed endings."""
    if previous and previous.get("actualEndTime"):
        return None

    stream = dict(previous or {})
    stream.update({
        key: value for key, value in candidate.items()
        if not key.startswith("_")
    })
    was_live = bool(previous and previous.get("live"))
    was_end_pending = bool(
        previous and previous.get("availability") == "end_pending"
    )
    holodule_live = bool(candidate.get("_holodule_live"))
    scheduled_start = parse_scheduled_start(candidate)

    if video is None:
        # A missing record or failed request is not evidence that a stream ended.
        if was_live or was_end_pending:
            stream["live"] = True
            stream["availability"] = "end_pending" if was_end_pending else "live"
            stream["status"] = stream["availability"]
        elif holodule_live:
            stream["live"] = True
            stream["availability"] = "live"
            stream["status"] = "live"
        else:
            stream["live"] = False
            stream["availability"] = "upcoming"
            stream["status"] = "upcoming"
        stream.setdefault("broadcastState", "")
        stream.setdefault("actualEndTime", None)
        stream.setdefault("checkedAt", None)
        return stream

    snippet = video.get("snippet", {})
    live_details = video.get("liveStreamingDetails", {})
    broadcast_state = snippet.get("liveBroadcastContent", "")
    actual_end_time = live_details.get("actualEndTime")

    # An authoritative end timestamp removes the stream immediately.
    if actual_end_time:
        return None

    youtube_live = broadcast_state == "live" or (
        bool(live_details.get("actualStartTime")) and broadcast_state != "none"
    )
    if was_end_pending:
        if youtube_live:
            live = True
            availability = "live"
        elif broadcast_state == "none":
            # A second consecutive "none" result on a later workflow run confirms the end.
            return None
        else:
            # An ambiguous or incomplete response cannot confirm the ending.
            live = True
            availability = "end_pending"
    elif was_live:
        if youtube_live:
            live = True
            availability = "live"
        elif broadcast_state == "none":
            # First negative result: retain it and confirm on the next scheduled run.
            live = True
            availability = "end_pending"
        else:
            # Do not turn a known live stream off on an unexpected API state.
            live = True
            availability = "live"
    else:
        live = youtube_live or holodule_live
        if live:
            availability = "live"
        elif scheduled_start is None or scheduled_start > now:
            availability = "upcoming"
        else:
            # A checked, non-live stream whose scheduled time has passed is stale.
            return None

    stream["live"] = live
    stream["availability"] = availability
    stream["status"] = availability
    stream["broadcastState"] = broadcast_state or stream.get("broadcastState", "")
    stream["actualEndTime"] = None
    stream["checkedAt"] = checked_at

    title = str(snippet.get("title") or "").strip()
    if title:
        stream["title"] = title
    elif not stream.get("title"):
        stream["title"] = "配信予定"
    channel_id = snippet.get("channelId")
    if channel_id:
        stream["channelId"] = channel_id

    actual_start = live_details.get("actualStartTime")
    if actual_start:
        stream["startsAt"] = actual_start
    elif live_details.get("scheduledStartTime") and not stream.get("startsAt"):
        stream["startsAt"] = live_details["scheduledStartTime"]

    return stream


def main() -> None:
    old_payload = {}
    previous_by_url: dict[str, dict] = {}
    previous_ended_urls: set[str] = set()
    if OUTPUT.exists():
        try:
            old_payload = json.loads(OUTPUT.read_text(encoding="utf-8"))
            previous_by_url = {
                item["url"]: item
                for item in old_payload.get("streams", [])
                if isinstance(item, dict) and item.get("url")
            }
            previous_ended_urls = {
                str(url) for url in old_payload.get("endedUrls", [])
                if isinstance(url, str) and url
            }
        except (OSError, json.JSONDecodeError, AttributeError, TypeError):
            old_payload = {}
            previous_by_url = {}

    html = fetch(SOURCE_URL)
    parser = ScheduleParser()
    parser.feed(html)

    source_urls = {item["url"] for item in parser.items if item.get("url")}
    # Keep an ended marker while Holodule continues to list that card. If the
    # source temporarily yields no cards, retain the markers rather than
    # accidentally reviving a finished broadcast on the next successful run.
    ended_urls = (
        previous_ended_urls & source_urls
        if parser.items
        else set(previous_ended_urls)
    )

    now = datetime.now(JST)
    today = now.date()
    candidates_by_url: dict[str, dict] = {}
    parsed_count = 0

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
        if url in candidates_by_url or url in ended_urls:
            continue
        previous = previous_by_url.get(url)
        # Legacy rows may still carry an authoritative end timestamp.
        if previous and previous.get("actualEndTime"):
            ended_urls.add(url)
            continue

        starts_at = datetime(
            stream_date.year, stream_date.month, stream_date.day,
            hour, minute, tzinfo=JST,
        )
        holodule_live = indicates_holodule_live(item)
        candidate = {
            "start": f"{hour:02d}:{minute:02d}",
            "date": stream_date.isoformat(),
            "startsAt": (
                previous.get("startsAt")
                if previous and previous.get("live") and previous.get("startsAt")
                else starts_at.isoformat()
            ),
            "title": (
                previous.get("title")
                if previous and previous.get("title") and previous.get("title") != "配信予定"
                else item.get("title_hint") or ""
            ),
            "talent": talent,
            "live": bool(previous and previous.get("live")),
            "availability": (
                previous.get("availability")
                if previous else ("live" if holodule_live else "upcoming")
            ),
            "status": (
                previous.get("status")
                if previous else ("live" if holodule_live else "upcoming")
            ),
            "broadcastState": previous.get("broadcastState", "") if previous else "",
            "actualEndTime": None,
            "checkedAt": previous.get("checkedAt") if previous else None,
            "channelId": previous.get("channelId", "") if previous else "",
            "url": url,
            "_holodule_live": holodule_live,
        }

        # Archive-less broadcasts cannot leave a replay behind to establish
        # their end state. Expire them after 12 hours to prevent stale LIVE rows.
        if is_expired_unarchived_stream(candidate, now):
            ended_urls.add(url)
            continue

        # Retain the existing 30-minute grace period for a delayed broadcast;
        # older non-live cards are no longer useful in the dashboard list.
        if (
            not candidate["live"]
            and candidate["availability"] != "end_pending"
            and starts_at < now - timedelta(minutes=PRIORITY_BEFORE_MINUTES)
            and not holodule_live
        ):
            continue
        candidates_by_url[url] = candidate

    # Continue checking active streams even if a Holodule refresh temporarily
    # removes their cards. This prevents a vanished card from leaving a stale
    # live indicator on the dashboard forever.
    for url, previous in previous_by_url.items():
        if url in candidates_by_url or previous.get("actualEndTime"):
            continue
        if previous.get("live") or previous.get("availability") == "end_pending":
            if is_expired_unarchived_stream(previous, now):
                ended_urls.add(url)
                continue
            candidate = dict(previous)
            candidate["_holodule_live"] = False
            candidates_by_url[url] = candidate

    streams_to_check = list(candidates_by_url.values())
    selected_urls = select_video_urls(streams_to_check, now)
    selected_video_ids = [
        video_id
        for url in selected_urls
        if (video_id := extract_video_id(url))
    ]
    try:
        youtube_details = get_youtube_video_details(selected_video_ids)
    except Exception as error:
        # Keep the previous status intact if the API client itself fails unexpectedly.
        print(f"YouTube Data API unavailable; preserving cached status: {type(error).__name__}")
        youtube_details = {}

    checked_at = datetime.now(JST).isoformat()
    streams = []
    for url, candidate in candidates_by_url.items():
        previous = previous_by_url.get(url)
        video_id = extract_video_id(url)
        video = (
            youtube_details.get(video_id)
            if url in selected_urls and video_id
            else None
        )
        merged = merge_stream_status(candidate, previous, video, now, checked_at)
        if merged is not None:
            streams.append(merged)
        elif url in source_urls and video is not None:
            snippet = video.get("snippet", {})
            live_details = video.get("liveStreamingDetails", {})
            confirmed_by_second_check = (
                previous
                and previous.get("availability") == "end_pending"
                and snippet.get("liveBroadcastContent") == "none"
            )
            if live_details.get("actualEndTime") or confirmed_by_second_check:
                ended_urls.add(url)

    # Enrich newly seen entries without titles. Existing titles are retained.
    pending = [stream for stream in streams if not stream.get("title")]
    title_success = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(get_video_title, stream["url"]): stream for stream in pending}
        for future in as_completed(futures):
            try:
                title = future.result()
            except Exception as error:
                print(f"Title lookup failed: {type(error).__name__}")
                title = None
            if title:
                futures[future]["title"] = title
                title_success += 1

    for stream in streams:
        if not stream.get("title"):
            stream["title"] = "配信予定"

    streams.sort(key=lambda item: item.get("startsAt", ""))
    payload = {
        "updatedAt": datetime.now(JST).isoformat(),
        "checkedAt": datetime.now(JST).isoformat(),
        "source": SOURCE_URL,
        "endedUrls": sorted(ended_urls),
        "streams": streams,
    }
    OUTPUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    priority_count = sum(
        1 for stream in streams_to_check if is_priority_stream(stream, now)
    )
    rotated_count = len(selected_urls - {
        stream["url"] for stream in streams_to_check if is_priority_stream(stream, now)
    })
    print(
        f"Found {len(parser.items)} YouTube links; parsed {parsed_count} times; "
        f"checked {len(selected_urls)} videos ({priority_count} priority + "
        f"{rotated_count} rotating); saved {len(streams)} upcoming/live streams; "
        f"kept {sum(1 for stream in streams if stream.get('live'))} live streams; "
        f"retrieved {title_success}/{len(pending)} missing titles."
    )


if __name__ == "__main__":
    main()
