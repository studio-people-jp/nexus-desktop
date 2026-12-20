const clockEl = document.getElementById("clock");
const dateEl = document.getElementById("date");
const yearEl = document.getElementById("year");
const todayLabel = document.getElementById("today-label");

function updateClock() {
  const now = new Date();
  const time = new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23"
  }).formatToParts(now);

  const part = (type) => time.find((item) => item.type === type)?.value ?? "00";
  clockEl.innerHTML = `${part("hour")}:${part("minute")}<span>:${part("second")}</span>`;

  dateEl.textContent = new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long"
  }).format(now);

  if (todayLabel) {
    todayLabel.textContent = new Intl.DateTimeFormat("en", {
      timeZone: "Asia/Tokyo",
      month: "short",
      day: "2-digit",
      year: "numeric"
    }).format(now).toUpperCase();
  }

  if (yearEl) {
    yearEl.textContent = new Intl.DateTimeFormat("en", {
      timeZone: "Asia/Tokyo",
      year: "numeric"
    }).format(now);
  }
}

updateClock();
setInterval(updateClock, 1000);



// NEXUS stationery and gadget news feeds
function renderNewsFeed(payload, listId, updatedId, emptyMessage) {
  const list = document.getElementById(listId);
  const updated = document.getElementById(updatedId);
  if (!list || !updated) return;

  const items = Array.isArray(payload.items) ? payload.items.slice(0, 8) : [];
  list.replaceChildren();

  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "news-empty";
    empty.textContent = emptyMessage;
    list.append(empty);
  } else {
    for (const item of items) {
      const article = document.createElement("article");
      article.className = "news-item";

      const meta = document.createElement("div");
      meta.className = "news-item-meta";
      const metaText = document.createElement("span");
      metaText.textContent = [item.brand, item.publishedAt].filter(Boolean).join(" · ");
      meta.append(metaText);
      if (item.sourceType) {
        const sourceBadge = document.createElement("span");
        sourceBadge.className = "news-source-badge";
        sourceBadge.textContent = item.sourceType === "official" ? "公式" : "専門メディア";
        meta.append(sourceBadge);
      }

      const title = document.createElement(item.url ? "a" : "strong");
      title.className = "news-item-title";
      title.textContent = item.title || "タイトル未設定";
      if (item.url) {
        title.href = item.url;
        title.target = "_blank";
        title.rel = "noopener noreferrer";
      }

      const summary = document.createElement("p");
      summary.className = "news-item-summary";
      summary.textContent = item.summary || "";

      article.append(meta, title);
      if (summary.textContent) article.append(summary);
      if (item.price || item.releaseDate) {
        const detail = document.createElement("div");
        detail.className = "news-item-detail";
        detail.textContent = [item.price, item.releaseDate].filter(Boolean).join(" ／ ");
        article.append(detail);
      }
      list.append(article);
    }
  }

  setupNewsAutoScroll(list);

  updated.textContent = payload.updatedAt
    ? "更新 " + new Date(payload.updatedAt).toLocaleTimeString("ja-JP", {hour:"2-digit", minute:"2-digit", timeZone:"Asia/Tokyo"})
    : "更新時刻不明";
}

async function loadNewsFeed(file, listId, updatedId, emptyMessage) {
  try {
    const response = await fetch(file + "?ts=" + Date.now(), {cache:"no-store"});
    if (!response.ok) throw new Error(file + " unavailable");
    renderNewsFeed(await response.json(), listId, updatedId, emptyMessage);
  } catch (error) {
    const list = document.getElementById(listId);
    const updated = document.getElementById(updatedId);
    if (list) list.textContent = "ニュースデータを取得できません。";
    if (updated) updated.textContent = "接続エラー";
  }
}

function loadAllNewsFeeds() {
  loadNewsFeed("stationery-news.json", "stationery-news-list", "stationery-updated", "現在、新しい文房具ニュースはありません。");
  loadNewsFeed("gadget-news.json", "gadget-news-list", "gadget-updated", "現在、新しいガジェットニュースはありません。");
}

loadAllNewsFeeds();
setInterval(loadAllNewsFeeds, 5 * 60 * 1000);
window.addEventListener("resize", restartNewsAutoScroll);


// News ticker: keep four cards visible and loop upward when there are more.
const newsScrollStates = new Map();

function setupNewsAutoScroll(list) {
  if (!list) return;
  const listId = list.id;
  const previous = newsScrollStates.get(listId);
  if (previous?.frame) cancelAnimationFrame(previous.frame);
  newsScrollStates.delete(listId);

  list.querySelectorAll("[data-news-clone]").forEach((clone) => clone.remove());
  list.style.transform = "translate3d(0, 0, 0)";
  const columnContent = list.closest(".column-content");
  if (!columnContent) return;
  columnContent.style.height = "auto";
  columnContent.style.overflow = "hidden";

  const originals = Array.from(list.children);
  if (originals.length <= 4) return;

  requestAnimationFrame(() => {
    const listTop = list.getBoundingClientRect().top;
    const visibleHeight = originals[3].getBoundingClientRect().bottom - columnContent.getBoundingClientRect().top;
    const cycleHeight = originals[originals.length - 1].getBoundingClientRect().bottom - listTop;
    if (!visibleHeight || !cycleHeight || cycleHeight <= visibleHeight + 2) return;

    columnContent.style.height = visibleHeight + "px";
    originals.forEach((item) => {
      const clone = item.cloneNode(true);
      clone.dataset.newsClone = "true";
      list.append(clone);
    });

    let offset = 0;
    let previousTime = 0;
    const speed = 22;
    const state = { frame: 0 };
    const tick = (now) => {
      if (!previousTime) previousTime = now;
      const elapsed = Math.min((now - previousTime) / 1000, 0.05);
      previousTime = now;
      offset += speed * elapsed;
      if (offset >= cycleHeight) offset -= cycleHeight;
      list.style.transform = `translate3d(0, ${-offset}px, 0)`;
      state.frame = requestAnimationFrame(tick);
    };
    state.frame = requestAnimationFrame(tick);
    newsScrollStates.set(listId, state);
  });
}

function restartNewsAutoScroll() {
  ["stationery-news-list", "gadget-news-list"].forEach((id) => {
    const list = document.getElementById(id);
    if (list) setupNewsAutoScroll(list);
  });
}

// NEXUS hololive schedule renderer
const hololiveViewport = document.getElementById("hololive-viewport");
const hololiveList = document.getElementById("hololive-stream-list");
const hololiveUpdated = document.getElementById("hololive-updated");
let scrollTimer = null;

function getStreamStartTime(stream) {
  if (stream.startsAt) {
    const timestamp = Date.parse(stream.startsAt);
    return Number.isFinite(timestamp) ? timestamp : null;
  }

  // Fallback for schedule entries that contain a date and a HH:mm start only.
  if (stream.date && stream.start) {
    const timestamp = Date.parse(`${stream.date}T${stream.start}:00+09:00`);
    return Number.isFinite(timestamp) ? timestamp : null;
  }

  return null;
}

function renderHololiveSchedule(payload) {
  const now = Date.now();
  const streams = (Array.isArray(payload.streams) ? payload.streams : [])
    .filter((stream) => {
      const startTime = getStreamStartTime(stream);
      return startTime !== null && startTime > now;
    })
    .sort((a, b) => getStreamStartTime(a) - getStreamStartTime(b));

  if (!streams.length) {
    hololiveList.innerHTML = '<div class="hololive-empty">現在、これ以降の配信予定はありません。</div>';
    hololiveUpdated.textContent = payload.updatedAt
      ? "UPDATED " + new Date(payload.updatedAt).toLocaleTimeString("ja-JP", {hour:"2-digit",minute:"2-digit",timeZone:"Asia/Tokyo"})
      : "NO UPCOMING STREAMS";
    if (scrollTimer) cancelAnimationFrame(scrollTimer);
    return;
  }

  hololiveList.replaceChildren();
  for (const stream of streams) {
    const row = document.createElement("article");
    row.className = "hololive-stream" + (stream.live ? " is-live" : "");

    const time = document.createElement("div");
    time.className = "hololive-stream-time";
    time.textContent = stream.end ? stream.start + "〜" + stream.end : stream.start + "〜";

    const body = document.createElement("div");
    body.className = "hololive-stream-body";
    const title = document.createElement("strong");
    title.className = "hololive-stream-title";
    title.textContent = stream.title || "配信タイトル未設定";
    const talent = document.createElement("span");
    talent.className = "hololive-stream-talent";
    talent.textContent = stream.talent || "配信者未設定";
    body.append(title, talent);

    row.append(time, body);
    if (stream.live) {
      const badge = document.createElement("span");
      badge.className = "hololive-live-badge";
      badge.textContent = "LIVE";
      row.append(badge);
    }
    if (stream.url) {
      row.tabIndex = 0;
      row.setAttribute("role", "link");
      row.addEventListener("click", () => window.open(stream.url, "_blank", "noopener,noreferrer"));
    }
    hololiveList.append(row);
  }

  if (payload.updatedAt) {
    hololiveUpdated.textContent = "UPDATED " + new Date(payload.updatedAt).toLocaleTimeString("ja-JP", {hour:"2-digit",minute:"2-digit",timeZone:"Asia/Tokyo"});
  } else {
    hololiveUpdated.textContent = "SCHEDULE";
  }
  // Duplicate the schedule once so the upward ticker can loop seamlessly.
  const originalRows = Array.from(hololiveList.children);
  originalRows.forEach((row, index) => {
    const clone = row.cloneNode(true);
    if (streams[index]?.url) {
      clone.addEventListener("click", () => window.open(streams[index].url, "_blank", "noopener,noreferrer"));
    }
    hololiveList.append(clone);
  });
  startHololiveAutoScroll();
}

function startHololiveAutoScroll() {
  if (scrollTimer) cancelAnimationFrame(scrollTimer);
  hololiveList.style.transform = "translate3d(0, 0, 0)";

  requestAnimationFrame(() => {
    // The second half is a copy of the first, allowing a seamless upward loop.
    const cycleHeight = hololiveList.scrollHeight / 2;
    if (cycleHeight <= hololiveViewport.clientHeight + 2) return;

    let offset = 0;
    let previousTime = 0;
    const speed = 34;

    const tick = (now) => {
      if (!previousTime) previousTime = now;
      const elapsed = Math.min((now - previousTime) / 1000, 0.05);
      previousTime = now;

      offset += speed * elapsed;
      if (offset >= cycleHeight) offset -= cycleHeight;
      hololiveList.style.transform = `translate3d(0, ${-offset}px, 0)`;
      scrollTimer = requestAnimationFrame(tick);
    };

    scrollTimer = requestAnimationFrame(tick);
  });
}

async function loadHololiveSchedule() {
  try {
    const response = await fetch("schedule.json?ts=" + Date.now(), {cache:"no-store"});
    if (!response.ok) throw new Error("schedule.json unavailable");
    renderHololiveSchedule(await response.json());
  } catch (error) {
    hololiveList.innerHTML = '<div class="hololive-empty">配信予定データの読み込みに失敗しました。</div>';
    hololiveUpdated.textContent = "CONNECTION ERROR";
  }
}

if (hololiveViewport && hololiveList && hololiveUpdated) {
  loadHololiveSchedule();
  // Re-check the current time regularly so streams disappear once their start time passes.
  setInterval(loadHololiveSchedule, 60 * 1000);
  window.addEventListener("resize", startHololiveAutoScroll);
}
