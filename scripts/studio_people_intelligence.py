#!/usr/bin/env python3
"""Generate a read-only STUDIO PEOPLE improvement report with the OpenAI Responses API."""

import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

MODEL = os.getenv("OPENAI_MODEL", "gpt-6.3-astra")
API_URL = "https://api.openai.com/v1/responses"
JST = ZoneInfo("Asia/Tokyo")

PROJECT_CONTEXT = """
STUDIO PEOPLE is a stationery-focused creator and web project.
Its public website is studio-people-jp.github.io.
Its NEXUS Desktop project is a personal dashboard with stationery news,
gadget news, Hololive schedule data, and YouTube/social metrics.
STUDIO PEOPLE INTELLIGENCE is an internal improvement function:
it inspects, analyzes, and proposes improvements. It must not directly
change website content, publish articles, modify repository files other
than its own report, or make decisions that require the owner's approval.
Prioritize concrete, low-risk improvements supported by the supplied context.
If information is missing, state the uncertainty instead of inventing facts.
"""

def main() -> None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not configured; no API request was sent.")

    now = datetime.now(JST)
    prompt = f"""
{PROJECT_CONTEXT}

Create the first daily improvement report for {now.isoformat()}.
Return one valid JSON object and nothing else, with this structure:
{{
  "date": "YYYY-MM-DD",
  "summary": "short overall assessment",
  "findings": [
    {{"area": "website|nexus|youtube|data", "observation": "...", "evidence": "..."}}
  ],
  "proposals": [
    {{"title": "...", "reason": "...", "priority": "high|medium|low",
      "effort": "small|medium|large", "approval_required": true}}
  ],
  "unknowns": ["facts that need inspection or owner input"]
}}
Provide at most 3 findings and 3 proposals. Do not claim to have inspected live
repositories or analytics; this run only has the project context above.
All proposals must be recommendations, not executed changes.
"""

    payload = json.dumps({
        "model": MODEL,
        "input": prompt,
        "max_output_tokens": 1400,
        "store": False,
    }).encode("utf-8")

    request = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"OpenAI API returned HTTP {exc.code}: {detail[:1000]}") from exc

    text_parts = []
    for item in data.get("output", []):
        if item.get("type") == "message":
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    text_parts.append(content.get("text", ""))

    output_text = "\n".join(text_parts).strip()
    if not output_text:
        raise SystemExit("The API response did not contain output text.")

    try:
        report = json.loads(output_text)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"The model did not return valid JSON: {exc}") from exc

    report["generated_at"] = now.isoformat()
    report["model"] = MODEL
    report["status"] = "proposal_only"

    output_dir = Path("intelligence/reports")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{now:%Y-%m-%d}.json"
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Report generated: {output_path}")

if __name__ == "__main__":
    main()
