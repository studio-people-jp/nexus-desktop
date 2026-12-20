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


// Long labels stay on one line and scroll gently instead of wrapping.
function applyNexusMarquees(root = document) {
  const targets = root.querySelectorAll(
    ".schedule-details strong, .schedule-details span, .column-content p, .hololive-stream-title, .hololive-stream-talent"
  );

  for (const element of targets) {
    if (element.dataset.marqueeReady === "true") continue;
    const value = element.textContent.trim();
    if (Array.from(value).length < 10) continue;

    element.dataset.marqueeReady = "true";
    element.classList.add("nexus-marquee");
    element.setAttribute("aria-label", value);

    const track = document.createElement("span");
    track.className = "nexus-marquee-track";
    const first = document.createElement("span");
    first.textContent = value;
    const second = document.createElement("span");
    second.textContent = value;
    second.setAttribute("aria-hidden", "true");
    track.append(first, second);
    element.replaceChildren(track);
    track.style.setProperty("--marquee-duration", `${Math.max(5, Array.from(value).length * 0.32)}s`);
    track.style.setProperty("--marquee-steps", String(Array.from(value).length + 6));
  }
}

applyNexusMarquees();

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
    if (scrollTimer) clearInterval(scrollTimer);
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
  applyNexusMarquees(hololiveList);
  // Size the viewport to at most the height of the first ten stream rows.
  requestAnimationFrame(() => {
    const rows = Array.from(hololiveList.children).slice(0, 5);
    const listStyle = getComputedStyle(hololiveList);
    const verticalPadding = parseFloat(listStyle.paddingTop) + parseFloat(listStyle.paddingBottom);
    const rowsHeight = rows.reduce((total, row) => total + row.getBoundingClientRect().height, 0);
    const targetHeight = Math.ceil(rowsHeight + verticalPadding);
    hololiveViewport.style.height = targetHeight + "px";
    hololiveViewport.style.minHeight = "0px";
    hololiveViewport.style.flex = "0 0 auto";
    startHololiveAutoScroll();
  });
}

function startHololiveAutoScroll() {
  if (scrollTimer) cancelAnimationFrame(scrollTimer);
  hololiveList.style.transform = "translate3d(0, 0, 0)";

  requestAnimationFrame(() => {
    const maxOffset = hololiveList.scrollHeight - hololiveViewport.clientHeight;
    if (maxOffset <= 2) return;

    let offset = 0;
    let direction = 1;
    let previousTime = 0;
    let pauseUntil = 0;
    const speed = 34;

    const tick = (now) => {
      if (!previousTime) previousTime = now;
      const elapsed = Math.min((now - previousTime) / 1000, 0.05);
      previousTime = now;

      if (now >= pauseUntil) {
        offset += direction * speed * elapsed;
        if (offset >= maxOffset) {
          offset = maxOffset;
          direction = -1;
          pauseUntil = now + 800;
        } else if (offset <= 0) {
          offset = 0;
          direction = 1;
          pauseUntil = now + 800;
        }
        hololiveList.style.transform = `translate3d(0, ${-offset}px, 0)`;
      }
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
