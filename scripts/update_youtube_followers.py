#!/usr/bin/env python3
"""Fetch the public subscriber count for PEOPLE STATIONERY."""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CHANNEL_ID = "UCkH47sautiumhqAx98VlOiQ"
OUTPUT = Path("youtube-followers.json")


def main() -> None:
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GitHub Actions secret YOUTUBE_API_KEY is not configured.")

    params = urlencode({
        "part": "snippet,statistics",
        "id": CHANNEL_ID,
        "key": api_key,
    })
    request = Request(
        "https://www.googleapis.com/youtube/v3/channels?" + params,
        headers={"Accept": "application/json", "User-Agent": "NEXUS-Desktop/1.0"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        # Do not print the request URL: it contains the API key.
        detail = error.read().decode("utf-8", errors="replace")
        try:
            reason = json.loads(detail).get("error", {}).get("message", "API request failed")
        except json.JSONDecodeError:
            reason = "API request failed"
        raise RuntimeError(f"YouTube Data API returned HTTP {error.code}: {reason}") from None
    except URLError as error:
        raise RuntimeError(f"Could not reach YouTube Data API: {error.reason}") from None

    items = payload.get("items", [])
    if not items:
        raise RuntimeError("The specified YouTube channel was not found.")
    channel = items[0]
    if channel.get("id") != CHANNEL_ID:
        raise RuntimeError("YouTube API returned a different channel ID.")

    statistics = channel.get("statistics", {})
    if statistics.get("hiddenSubscriberCount") is True:
        raise RuntimeError("The channel's subscriber count is hidden.")
    raw_count = statistics.get("subscriberCount")
    if raw_count is None or not str(raw_count).isdigit():
        raise RuntimeError("YouTube API did not return a public subscriber count.")

    result = {
        "channel_id": CHANNEL_ID,
        "channel_title": channel.get("snippet", {}).get("title", "PEOPLE STATIONERY"),
        "subscriber_count": int(raw_count),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "YouTube Data API v3",
    }
    content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=OUTPUT.parent, delete=False
    ) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    temporary_path.replace(OUTPUT)

    print(
        f"Updated {result['channel_title']} ({CHANNEL_ID}): "
        f"{result['subscriber_count']} subscribers."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
