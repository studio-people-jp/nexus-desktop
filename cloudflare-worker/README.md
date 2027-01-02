# STUDIO PEOPLE INTELLIGENCE — Cloudflare Worker

This Worker is the externally-triggered execution endpoint. cron-job.org calls it; it inspects the public GitHub repositories, asks the OpenAI Responses API for evidence-based findings, and saves a dated JSON report to the NEXUS repository.

## Secrets

Set these in Cloudflare Dashboard → Workers & Pages → this Worker → Settings → Variables and Secrets:

- `CRON_SECRET`: a long, random secret used only by cron-job.org.
- `GITHUB_TOKEN`: a GitHub token with Contents read/write access to `studio-people-jp/nexus-desktop` and read access to `studio-people-jp/studio-people-jp.github.io`.
- `OPENAI_API_KEY`: OpenAI API key. API billing is separate from ChatGPT; have the account holder/parent or guardian review billing before enabling it.

Never put secret values in this repository or share them in chat.

## Deploy

1. In Cloudflare Dashboard, create a Worker named `studio-people-intelligence`.
2. Paste the contents of `src/index.js` into the Worker editor and deploy.
3. Add the three values above as **Secret** bindings (not plaintext vars), then deploy again.
4. Confirm `https://studio-people-intelligence.<your-subdomain>.workers.dev/health` returns `{"service":"STUDIO PEOPLE INTELLIGENCE","status":"online"}`.

## cron-job.org

Create a daily job:

- URL: `https://studio-people-intelligence.<your-subdomain>.workers.dev/run`
- Method: `POST`
- Time: `07:30`
- Timezone: `Asia/Tokyo`
- Header: `Authorization: Bearer <the same CRON_SECRET>`

Do not put the secret in the URL or request body. Keep the job private.

## Behavior and limits

- Reads repository trees and a bounded selection of source files from the official website and NEXUS.
- Saves reports to `intelligence/reports/YYYY-MM-DD.json`.
- Only writes its own report. It does not alter website code, publish articles, or perform proposals automatically.
- Does not inspect private YouTube/Instagram analytics or browser-only behavior.
- A successful HTTP response means the report was saved; an error response includes the failed stage.
