const clockEl = document.getElementById("clock");
const dateEl = document.getElementById("date");
const yearEl = document.getElementById("year");
const todayLabel = document.getElementById("today-label");

function updateClock() {
  const now = new Date();
  const time = new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo", hour: "2-digit", minute: "2-digit",
    second: "2-digit", hourCycle: "h23"
  }).formatToParts(now);
  const part = (type) => time.find((item) => item.type === type)?.value ?? "00";
  clockEl.innerHTML = `${part("hour")}:${part("minute")}<span>:${part("second")}</span>`;
  dateEl.textContent = new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo", year: "numeric", month: "long",
    day: "numeric", weekday: "long"
  }).format(now);
  todayLabel.textContent = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Tokyo", month: "short", day: "2-digit", year: "numeric"
  }).format(now).toUpperCase();
  yearEl.textContent = new Intl.DateTimeFormat("en", {timeZone:"Asia/Tokyo",year:"numeric"}).format(now);
}
updateClock();
setInterval(updateClock, 1000);

const refreshButton = document.getElementById("refresh-button");
const trendList = document.getElementById("post-list");
const countEl = document.getElementById("post-count");
const statusEl = document.getElementById("feed-status");

function animateRefresh() {
  refreshButton.animate(
    [{transform:"rotate(0deg)"},{transform:"rotate(360deg)"}],
    {duration:450,easing:"ease-out"}
  );
}

function renderTrends(trends, fetchedAt) {
  trendList.replaceChildren();
  if (!Array.isArray(trends) || trends.length === 0) {
    const empty = document.createElement("div");
    empty.className = "trend-empty";
    empty.textContent = "No trend data yet. Run the “Update X trends” workflow in GitHub Actions.";
    trendList.append(empty);
    countEl.textContent = "0 ITEMS";
    statusEl.innerHTML = '<span class="demo-dot"></span> NO DATA';
    return;
  }

  trends.forEach((trend, index) => {
    const link = document.createElement("a");
    link.className = "trend-item";
    link.href = `https://x.com/search?q=${encodeURIComponent(trend.name)}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";

    const rank = document.createElement("span");
    rank.className = "trend-rank";
    rank.textContent = String(index + 1).padStart(2, "0");

    const details = document.createElement("span");
    details.className = "trend-details";
    const name = document.createElement("strong");
    name.className = "trend-name";
    name.textContent = trend.name;
    const meta = document.createElement("span");
    meta.className = "trend-meta";
    meta.textContent = trend.postCount
      ? `${Number(trend.postCount).toLocaleString("ja-JP")} posts`
      : "X trend";
    details.append(name, meta);

    const arrow = document.createElement("span");
    arrow.className = "trend-arrow";
    arrow.textContent = "↗";
    link.append(rank, details, arrow);
    trendList.append(link);
  });

  countEl.textContent = `${trends.length} ITEMS`;
  statusEl.innerHTML = '<span class="demo-dot"></span> X API DATA';
  if (fetchedAt) {
    const date = new Date(fetchedAt);
    statusEl.title = `Updated: ${date.toLocaleString("ja-JP")}`;
  }
}

async function loadTrends() {
  animateRefresh();
  refreshButton.disabled = true;
  try {
    const response = await fetch(`trends.json?t=${Date.now()}`, {cache:"no-store"});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    renderTrends(payload.trends, payload.fetchedAt);
  } catch (error) {
    trendList.replaceChildren();
    const message = document.createElement("div");
    message.className = "trend-empty";
    message.textContent = "Could not load trend data. Please try again later.";
    trendList.append(message);
    countEl.textContent = "— ITEMS";
    statusEl.innerHTML = '<span class="demo-dot"></span> OFFLINE';
    console.error("NEXUS trend loading error:", error);
  } finally {
    refreshButton.disabled = false;
  }
}
refreshButton.addEventListener("click", loadTrends);
loadTrends();
