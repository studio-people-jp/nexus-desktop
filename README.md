# NEXUS — Desktop

A glass-inspired desktop dashboard concept with a live Japan-time clock and a sample social feed.

## Current features

- Live clock and date in the `Asia/Tokyo` time zone
- Split layout: clock on the left, post feed on the right
- Frosted-glass panels, soft ambient lighting, and responsive layout
- Sample posts to establish the feed design

## Run locally

Open `index.html` in a browser. No build step or dependencies are required.

## GitHub Pages

In the repository settings, open **Pages** and choose **Deploy from a branch**. Select the default branch and the `/ (root)` folder, then save.

## X integration

The current feed is intentionally demo content. Real X posts are not fetched yet. A future integration will need an approved data source and should keep any API credentials on a server-side component—not in browser JavaScript or a public repository.

## Project structure

- `index.html` — page structure
- `styles.css` — visual design and responsive rules
- `app.js` — clock and small interactions
