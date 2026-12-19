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

  todayLabel.textContent = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Tokyo",
    month: "short",
    day: "2-digit",
    year: "numeric"
  }).format(now).toUpperCase();

  yearEl.textContent = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Tokyo",
    year: "numeric"
  }).format(now);
}

updateClock();
setInterval(updateClock, 1000);


// NEXUS hololive schedule renderer
const hololiveViewport = document.getElementById("hololive-viewport");
const hololiveList = document.getElementById("hololive-stream-list");
const hololiveUpdated = document.getElementById("hololive-updated");
let scrollTimer = null;

function renderHololiveSchedule(payload) {
  const streams = Array.isArray(payload.streams) ? payload.streams.slice() : [];
  streams.sort((a, b) => String(a.startsAt || a.start || "").localeCompare(String(b.startsAt || b.start || "")));

  if (!streams.length) {
    hololiveList.innerHTML = '<div class="hololive-empty">配信予定データを取得できていません。<br>公式データ連携を設定すると、ここに一覧表示されます。</div>';
    hololiveUpdated.textContent = "NO SCHEDULE DATA";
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
  startHololiveAutoScroll();
}

function startHololiveAutoScroll() {
  if (scrollTimer) clearInterval(scrollTimer);
  hololiveViewport.scrollTop = 0;
  if (hololiveViewport.scrollHeight <= hololiveViewport.clientHeight) return;
  let direction = 1;
  scrollTimer = setInterval(() => {
    const max = hololiveViewport.scrollHeight - hololiveViewport.clientHeight;
    if (max <= 0) return;
    hololiveViewport.scrollTop += direction * 0.55;
    if (hololiveViewport.scrollTop >= max) direction = -1;
    if (hololiveViewport.scrollTop <= 0) direction = 1;
  }, 30);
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
  setInterval(loadHololiveSchedule, 15 * 60 * 1000);
  window.addEventListener("resize", startHololiveAutoScroll);
}
