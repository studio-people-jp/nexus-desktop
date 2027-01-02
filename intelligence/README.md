# STUDIO PEOPLE INTELLIGENCE

A read-only improvement-reporting process for STUDIO PEOPLE.

## Current scope

- Runs daily at 07:30 Asia/Tokyo and can be started manually.
- Uses the OpenAI Responses API when the `OPENAI_API_KEY` Actions secret exists.
- Writes dated JSON reports to `intelligence/reports/`.
- Produces recommendations only. It does not publish articles or modify site code.

## Enable AI reports

1. Obtain approval from the account holder / parent or guardian for any API billing.
2. Add an Actions repository secret named `OPENAI_API_KEY`.
3. Run **Actions → STUDIO PEOPLE INTELLIGENCE → Run workflow** once to test.
4. Review the generated report under `intelligence/reports/`.

If the secret is absent, the workflow only checks that the runner starts and skips the API call.
API usage is billed separately from ChatGPT. Never commit the API key to the repository.
