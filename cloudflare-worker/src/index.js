const API_VERSION = "2022-11-28";

function japanDate() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Tokyo", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
}
const REPOS = [
  "studio-people-jp/studio-people-jp.github.io",
  "studio-people-jp/nexus-desktop",
];

function json(data, status = 200) {
  return new Response(JSON.stringify(data, null, 2), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function encodeBase64Utf8(value) {
  const bytes = new TextEncoder().encode(value);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

async function githubRequest(url, token, init = {}) {
  const response = await fetch(url, {
    ...init,
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${token}`,
      "X-GitHub-Api-Version": API_VERSION,
      "User-Agent": "studio-people-intelligence/1.0",
      ...(init.headers || {}),
    },
  });
  const body = await response.text();
  if (!response.ok) throw new Error(`GitHub API ${response.status}: ${body.slice(0, 500)}`);
  return body ? JSON.parse(body) : {};
}

async function inspectRepo(fullName, token) {
  const tree = await githubRequest(
    `https://api.github.com/repos/${fullName}/git/trees/main?recursive=1`,
    token,
  );
  const paths = (tree.tree || []).filter((item) => item.type === "blob").map((item) => item.path);
  const preferred = paths
    .filter((path) =>
      /(^|\/)(README\.md|index\.html|package\.json|wrangler\.toml)$/i.test(path) ||
      /\.(html|css|js|mjs|json|yml|yaml|md)$/i.test(path)
    )
    .sort((a, b) => scorePath(b) - scorePath(a) || a.localeCompare(b))
    .slice(0, 18);

  let remaining = 24000;
  const files = [];
  for (const path of preferred) {
    if (remaining <= 0) break;
    try {
      const url = `https://raw.githubusercontent.com/${fullName}/main/${path.split("/").map(encodeURIComponent).join("/")}`;
      const response = await fetch(url, { headers: { "User-Agent": "studio-people-intelligence/1.0" } });
      if (!response.ok) continue;
      const source = (await response.text()).slice(0, Math.min(6000, remaining));
      files.push({ path, content: source });
      remaining -= source.length;
    } catch (_) {
      // Continue inspecting the remaining files if one public file cannot be read.
    }
  }

  return {
    repository: fullName,
    default_branch: "main",
    file_count: paths.length,
    important_paths: paths.filter((path) =>
      /(^|\/)(index\.html|README\.md|package\.json|wrangler\.toml)$/i.test(path) ||
      /(^|\/)\.github\/workflows\//.test(path)
    ).slice(0, 100),
    inspected_files: files,
  };
}

function scorePath(path) {
  let score = 0;
  if (path === "README.md" || path === "index.html") score += 100;
  if (/^data\//.test(path)) score += 35;
  if (/^scripts\//.test(path)) score += 30;
  if (/^\.github\/workflows\//.test(path)) score += 25;
  if (/^assets\//.test(path) || /^images\//.test(path)) score -= 20;
  if (/\.min\./.test(path)) score -= 50;
  if (/^article\d+\.html$/i.test(path)) score += 8;
  return score;
}

async function saveReport(report, token) {
  const date = japanDate();
  const path = `intelligence/reports/${date}.json`;
  const url = `https://api.github.com/repos/studio-people-jp/nexus-desktop/contents/${path}`;
  let sha;
  try {
    const existing = await githubRequest(url, token);
    sha = existing.sha;
  } catch (error) {
    if (!String(error.message).includes("GitHub API 404")) throw error;
  }

  const payload = {
    message: `STUDIO PEOPLE INTELLIGENCE report ${date}`,
    content: encodeBase64Utf8(JSON.stringify(report, null, 2) + "\n"),
    branch: "main",
    ...(sha ? { sha } : {}),
  };
  await githubRequest(url, token, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return path;
}

async function runIntelligence(env) {
  const inspected = [];
  for (const repo of REPOS) inspected.push(await inspectRepo(repo, env.GITHUB_TOKEN));

  const input = [
    "You are STUDIO PEOPLE INTELLIGENCE, an ongoing improvement function for a stationery creator ecosystem.",
    "Inspect the supplied live repository tree and source excerpts. Do not claim access to YouTube analytics, Instagram, private account data, or live browser behavior; those are not included.",
    "Find evidence-backed issues and opportunities across the official website and NEXUS. Prioritize maintainability, reliability, broken or stale data, usability, performance, accessibility, and consistency.",
    "Do not edit project source files, publish articles, or execute proposals. This run may only save its own report. Every finding must cite a repository and file path from the supplied material. Clearly label uncertainty.",
    "Return only valid JSON with keys: date, summary, inspected_repositories, findings, proposals, unknowns. findings should be objects with area, observation, evidence, impact, priority. proposals should be objects with title, reason, steps, priority, effort, approval_required. Limit to 5 findings and 5 proposals.",
    JSON.stringify({ inspected_at: new Date().toISOString(), repositories: inspected }),
  ].join("\n\n");

  const aiResponse = await fetch("https://api.openai.com/v1/responses", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.OPENAI_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: env.OPENAI_MODEL || "gpt-6.3-astra",
      input,
      max_output_tokens: 3000,
      store: false,
    }),
  });
  const aiText = await aiResponse.text();
  if (!aiResponse.ok) throw new Error(`OpenAI API ${aiResponse.status}: ${aiText.slice(0, 700)}`);
  const aiData = JSON.parse(aiText);
  const outputText = (aiData.output || [])
    .filter((item) => item.type === "message")
    .flatMap((item) => item.content || [])
    .filter((item) => item.type === "output_text")
    .map((item) => item.text)
    .join("\n")
    .trim();
  if (!outputText) throw new Error("OpenAI returned no output_text.");

  let report;
  try {
    report = JSON.parse(outputText);
  } catch (_) {
    throw new Error("AI response was not valid JSON; report was not saved.");
  }

  report.date = japanDate();
  report.generated_at = new Date().toISOString();
  report.model = env.OPENAI_MODEL || "gpt-6.3-astra";
  report.status = "proposal_only";
  report.inspected_repository_count = inspected.length;

  const savedPath = await saveReport(report, env.GITHUB_TOKEN);
  return { status: "success", report_path: savedPath, findings: (report.findings || []).length, proposals: (report.proposals || []).length };
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return json({ service: "STUDIO PEOPLE INTELLIGENCE", status: "online" });
    }
    if (request.method !== "POST" || url.pathname !== "/run") {
      return json({ error: "Not found" }, 404);
    }
    const supplied = request.headers.get("authorization") || "";
    if (!env.CRON_SECRET || supplied !== `Bearer ${env.CRON_SECRET}`) {
      return json({ error: "Unauthorized" }, 401);
    }
    if (!env.GITHUB_TOKEN || !env.OPENAI_API_KEY) {
      return json({ error: "Required Worker secrets are missing." }, 503);
    }
    try {
      const result = await runIntelligence(env);
      return json(result);
    } catch (error) {
      return json({ status: "error", message: String(error.message || error) }, 500);
    }
  },
};
