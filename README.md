# NEXUS — Desktop

A glass-inspired personal dashboard with a live Japan-time clock and a home for the schedules and updates you follow.

## Features

- Live clock and date in the `Asia/Tokyo` time zone
- Personal dashboard layout
- Live stationery and gadget news feeds, refreshed automatically
- Hololive Japan stream schedule with live-status checks and continuous scrolling

## Schedule integrations

The news and schedule panels are populated by GitHub Actions workflows and refreshed in the browser while the dashboard is open.

## Run locally

Open `index.html` in a browser.

## GitHub Pages

In repository Settings → Pages, choose **Deploy from a branch**, then select `main` and `/(root)`.

## Project structure

- `index.html` — page structure
- `styles.css` — visual design and responsive rules
- `app.js` — live Tokyo clock, news rotation, and Hololive schedule rendering

## YouTube live-status integration

The Holodule updater remains the source of scheduled entries. When the `YOUTUBE_API_KEY` GitHub Actions secret is configured, the updater checks those video IDs with YouTube Data API v3 (`videos.list`) and uses YouTube's `liveBroadcastContent` / `liveStreamingDetails` to determine whether a listed stream is live.

To enable it:
1. Create a YouTube Data API v3 API key in Google Cloud Console.
2. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**.
3. Set the secret name to `YOUTUBE_API_KEY` and paste the API key as its value.

The updater checks up to 50 video IDs per API request. The `videos.list` endpoint costs 1 quota unit per request. Without the secret, the updater falls back to Holodule's existing status detection.

Note: this verifies streams already listed by Holodule; it does not independently discover every live stream across all talent channels. Independent discovery would require a maintained list of official channel IDs and a separate quota-aware lookup strategy.
