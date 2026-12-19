# NEXUS — Desktop

A glass-inspired desktop dashboard with a live Japan-time clock and official X trends for Japan.

## Features

- Live clock and date in the `Asia/Tokyo` time zone
- Split layout: clock on the left, Japan trends on the right
- Trend links open the corresponding X search
- Trend data is fetched by a manually triggered GitHub Actions workflow

## X API setup

1. Create an X Developer app and obtain an app Bearer Token.
2. In this GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `X_BEARER_TOKEN` and paste the token there.
4. Open **Actions → Update X trends → Run workflow** to fetch the latest trends.
5. The workflow writes the response to `trends.json`; GitHub Pages then displays it.

**Never put the Bearer Token in `app.js`, `index.html`, or any public file.** The token must only be stored as a GitHub Actions secret.

The workflow is manual-only by design. Each run makes one Trends API request. X currently lists Trends at **US$0.010 per request** on its pay-per-use pricing page. Check the Developer Console for the current rate before enabling paid API usage. Do not add credits or payment details without a parent or guardian's approval.

The Japan location uses WOEID `23424856`.

## Run locally

Open `index.html` in a browser. A `trends.json` file is required for the trends panel.

## GitHub Pages

In repository Settings → Pages, choose **Deploy from a branch**, then select `main` and `/(root)`.

## Project structure

- `index.html` — page structure
- `styles.css` — visual design and responsive rules
- `app.js` — clock and trends display
- `trends.json` — latest retrieved trend data
- `.github/workflows/update-trends.yml` — manual X API fetch workflow
