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
  clockEl.textContent = `${part("hour")}:${part("minute")}`;
  const clockPanel = clockEl.closest(".clock-panel");
  if (clockPanel) {
    clockPanel.style.setProperty("--second-angle", `${(now.getSeconds() / 60) * 360}deg`);
  }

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

// Smoothly sweep the orange frame clockwise from 12 o'clock.
const clockPanel = clockEl.closest(".clock-panel");
const reduceClockMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
function animateClockAccent() {
  if (clockPanel) {
    const now = new Date();
    const progress = (now.getSeconds() + now.getMilliseconds() / 1000) / 60;
    clockPanel.style.setProperty("--second-angle", `${progress * 360}deg`);
  }
  if (!reduceClockMotion.matches) requestAnimationFrame(animateClockAccent);
}
if (reduceClockMotion.matches) {
  if (clockPanel) clockPanel.style.setProperty("--second-angle", `${(new Date().getSeconds() / 60) * 360}deg`);
} else {
  requestAnimationFrame(animateClockAccent);
}
reduceClockMotion.addEventListener?.("change", () => {
  if (!reduceClockMotion.matches) requestAnimationFrame(animateClockAccent);
});



// NEXUS stationery and gadget news feeds
const newsRotationTimers = new Map();

function createNewsArticle(item) {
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
  return article;
}

function renderNewsFeed(payload, listId, updatedId, emptyMessage) {
  const list = document.getElementById(listId);
  const updated = document.getElementById(updatedId);
  if (!list || !updated) return;

  const previousTimer = newsRotationTimers.get(listId);
  if (previousTimer) clearInterval(previousTimer);
  newsRotationTimers.delete(listId);

  const items = Array.isArray(payload.items) ? payload.items.slice(0, 4) : [];
  list.replaceChildren();

  const columnContent = list.parentElement;
  let pagination = columnContent?.querySelector(".news-pagination");
  if (!pagination && columnContent) {
    pagination = document.createElement("div");
    pagination.className = "news-pagination";
    pagination.setAttribute("aria-label", "ニュースの表示位置");
    columnContent.append(pagination);
  }
  if (pagination) {
    pagination.replaceChildren();
    pagination.hidden = items.length <= 1;
    items.forEach((_, index) => {
      const dot = document.createElement("span");
      dot.className = "news-pagination-dot";
      dot.setAttribute("aria-label", `${index + 1}件目`);
      pagination.append(dot);
    });
  }

  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "news-empty";
    empty.textContent = emptyMessage;
    list.append(empty);
  } else {
    let currentIndex = 0;
    let isTransitioning = false;

    const showItem = (index) => {
      if (pagination) {
        Array.from(pagination.children).forEach((dot, dotIndex) => {
          const active = dotIndex === index;
          dot.classList.toggle("is-active", active);
          if (active) dot.setAttribute("aria-current", "true");
          else dot.removeAttribute("aria-current");
        });
      }
      const article = createNewsArticle(items[index]);
      article.classList.add("news-item-enter");
      list.replaceChildren(article);

      // Start fully outside the right edge, then slide in while the edge
      // mask reveals the text. Remove the mask only after the motion ends.
      requestAnimationFrame(() => {
        requestAnimationFrame(() => article.classList.add("is-visible"));
      });

      const onEnterEnd = (event) => {
        if (event.target !== article || event.propertyName !== "transform") return;
        article.removeEventListener("transitionend", onEnterEnd);
        article.classList.add("is-settled");
        article.style.webkitMaskImage = "none";
        article.style.maskImage = "none";
        isTransitioning = false;
      };
      article.addEventListener("transitionend", onEnterEnd);
      window.setTimeout(() => {
        article.removeEventListener("transitionend", onEnterEnd);
        article.classList.add("is-settled");
        article.style.webkitMaskImage = "none";
        article.style.maskImage = "none";
        isTransitioning = false;
      }, 700);
    };

    showItem(currentIndex);
    if (items.length > 1) {
      const timer = setInterval(() => {
        if (isTransitioning) return;
        const current = list.querySelector(".news-item");
        if (!current) return;
        isTransitioning = true;
        current.classList.remove("is-visible");
        current.classList.add("is-exiting");

        let advanced = false;
        const advance = () => {
          if (advanced) return;
          advanced = true;
          current.removeEventListener("transitionend", onExitEnd);
          currentIndex = (currentIndex + 1) % items.length;
          showItem(currentIndex);
        };
        const onExitEnd = (event) => {
          if (event.target === current && event.propertyName === "transform") {
            advance();
          }
        };
        current.addEventListener("transitionend", onExitEnd);
        window.setTimeout(advance, 900);
      }, 5000);
      newsRotationTimers.set(listId, timer);
    }
  }

  const formatTime = (value) => value
    ? new Date(value).toLocaleTimeString("ja-JP", {hour:"2-digit", minute:"2-digit", timeZone:"Asia/Tokyo"})
    : null;
  const contentTime = formatTime(payload.updatedAt);
  const checkTime = formatTime(payload.checkedAt);
  updated.textContent = [
    contentTime ? "更新 " + contentTime : "更新時刻不明",
    checkTime ? "確認 " + checkTime : "確認待ち"
  ].join(" · ");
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


/* Public X profile metrics via FxTwitter's public profile endpoint. */
async function loadSocialFollowerCounts() {
  const count = document.getElementById("x-followers");
  const status = document.getElementById("x-followers-status");
  if (!count || !status) return;
  try {
    const response = await fetch("https://api.fxtwitter.com/2/profile/stardio_people", {
      cache: "no-store"
    });
    if (!response.ok) throw new Error("FxTwitter request failed");
    const payload = await response.json();
    const followers = payload?.user?.followers;
    if (payload?.code !== 200 || !Number.isFinite(followers)) {
      throw new Error("Follower count unavailable");
    }
    count.textContent = new Intl.NumberFormat("ja-JP").format(followers);
    status.textContent = "X · @stardio_people";
  } catch (error) {
    count.textContent = "—";
    status.textContent = "取得できません";
  }
}
loadSocialFollowerCounts();
setInterval(loadSocialFollowerCounts, 5 * 60 * 1000);


/* Public YouTube channel statistics are fetched by GitHub Actions and published as JSON. */
async function loadYouTubeFollowerCount() {
  const count = document.getElementById("youtube-followers");
  const status = document.getElementById("youtube-followers-status");
  if (!count || !status) return;
  try {
    const response = await fetch("youtube-followers.json?ts=" + Date.now(), {
      cache: "no-store"
    });
    if (!response.ok) throw new Error("YouTube stats file unavailable");
    const payload = await response.json();
    const subscribers = payload?.subscriber_count;
    if (
      payload?.channel_id !== "UCkH47sautiumhqAx98VlOiQ" ||
      !Number.isSafeInteger(subscribers) ||
      subscribers < 0
    ) {
      throw new Error("YouTube subscriber count not configured");
    }
    count.textContent = new Intl.NumberFormat("ja-JP").format(subscribers);
    status.textContent = "YouTube · PEOPLE STATIONERY";
  } catch (error) {
    count.textContent = "—";
    status.textContent = "取得待ち";
  }
}
loadYouTubeFollowerCount();
setInterval(loadYouTubeFollowerCount, 5 * 60 * 1000);


/* Instagram's official API is called by GitHub Actions, never from this public page.
   Only the public follower count is published in instagram-followers.json. */
async function loadInstagramFollowerCount() {
  const count = document.getElementById("instagram-followers");
  const status = document.getElementById("instagram-followers-status");
  if (!count || !status) return;
  try {
    const response = await fetch("instagram-followers.json?ts=" + Date.now(), {
      cache: "no-store"
    });
    if (!response.ok) throw new Error("Instagram stats file unavailable");
    const payload = await response.json();
    const followers = payload?.followers_count;
    if (payload?.username !== "people_statonery" || !Number.isFinite(followers)) {
      throw new Error("Instagram follower count not configured");
    }
    count.textContent = new Intl.NumberFormat("ja-JP").format(followers);
    status.textContent = "Meta API · @people_statonery";
  } catch (error) {
    count.textContent = "—";
    status.textContent = "Meta API設定待ち";
  }
}
loadInstagramFollowerCount();
setInterval(loadInstagramFollowerCount, 5 * 60 * 1000);

// NEXUS hololive schedule renderer
const hololiveViewport = document.getElementById("hololive-viewport");
const hololiveList = document.getElementById("hololive-stream-list");
const hololiveUpdated = document.getElementById("hololive-updated");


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

// NEXUS displays Japanese Hololive talents only (not EN/ID or HOLOSTARS).
const HOLOSTARS_JP_NAMES = new Set([
  "花咲みやび", "奏手イヅル", "アルランディス", "律可", "アステル・レダ",
  "岸堂天真", "夕刻ロベル", "影山シエン", "荒咬オウガ", "夜十神封魔",
  "羽継烏有", "水無世燐央"
]);
const NON_TALENT_CHANNEL_NAMES = new Set([
  "ホロライブ", "ホロドリ", "ホロスターズ", "アソビ★まわり隊！", "UNIT B"
]);

function isJapaneseHololiveTalent(stream) {
  const talent = String(stream.talent || "").trim();
  if (!talent || HOLOSTARS_JP_NAMES.has(talent) || NON_TALENT_CHANNEL_NAMES.has(talent)) {
    return false;
  }
  // AZKi is the active JP talent whose schedule label is Latin-only.
  return talent === "AZKi" || /[ぁ-んァ-ヶ一-龯]/u.test(talent);
}

let lastHololiveRenderSignature = null;

function renderHololiveSchedule(payload) {
  const now = Date.now();
  const japaneseStreams = (Array.isArray(payload.streams) ? payload.streams : [])
    .filter(isJapaneseHololiveTalent);
  const liveStreams = japaneseStreams.filter((stream) => stream.live);
  const upcomingStreams = japaneseStreams
    .filter((stream) => !stream.live)
    .filter((stream) => {
      const startTime = getStreamStartTime(stream);
      return startTime !== null && startTime > now;
    })
    .sort((a, b) => getStreamStartTime(a) - getStreamStartTime(b));

  // Preserve the current scroll position when polling returns the same visible
  // schedule. Rebuild only when its displayed contents actually change.
  if (payload.updatedAt) {
    hololiveUpdated.textContent = "UPDATED " + new Date(payload.updatedAt).toLocaleTimeString("ja-JP", {hour:"2-digit",minute:"2-digit",timeZone:"Asia/Tokyo"});
  } else {
    hololiveUpdated.textContent = "SCHEDULE";
  }
  const renderSignature = JSON.stringify([...liveStreams, ...upcomingStreams]);
  if (renderSignature === lastHololiveRenderSignature) return;
  lastHololiveRenderSignature = renderSignature;

  hololiveList.replaceChildren();

  const liveHeading = document.createElement("div");
  liveHeading.className = "hololive-section-label is-live-label";
  liveHeading.textContent = "NOW ON AIR";
  hololiveList.append(liveHeading);

  function createStreamRow(stream) {
    const row = document.createElement(stream.url ? "a" : "article");
    row.className = "hololive-stream" + (stream.live ? " is-live" : "");
    if (stream.availability === "unknown" || stream.availability === "end_pending") row.classList.add("is-status-unknown");

    const time = document.createElement("div");
    time.className = "hololive-stream-time";
    const date = document.createElement("span");
    date.className = "hololive-stream-date";
    const dateValue = stream.date || (stream.startsAt ? stream.startsAt.slice(0, 10) : "");
    if (dateValue) {
      const dateObject = new Date(dateValue + "T12:00:00+09:00");
      date.textContent = new Intl.DateTimeFormat("ja-JP", {
        timeZone: "Asia/Tokyo", month: "numeric", day: "numeric", weekday: "short"
      }).format(dateObject);
    }
    const timeValue = document.createElement("span");
    timeValue.className = "hololive-stream-time-value";
    timeValue.textContent = stream.end ? stream.start + "〜" + stream.end : stream.start + "〜";
    if (date.textContent) time.append(date);
    time.append(timeValue);

    const body = document.createElement("div");
    body.className = "hololive-stream-body";
    const title = document.createElement("strong");
    title.className = "hololive-stream-title";
    title.textContent = stream.title || "配信タイトル未設定";
    const talent = document.createElement("span");
    talent.className = "hololive-stream-talent";
    talent.textContent = stream.talent || "配信者未設定";
    body.append(title, talent);
    if (stream.availability === "unknown" || stream.availability === "end_pending") {
      const status = document.createElement("span");
      status.className = "hololive-stream-status";
      status.textContent = stream.availability === "end_pending" ? "配信終了を確認中" : "配信状態を確認中";
      body.append(status);
    }

    row.append(time, body);
    if (stream.url) {
      row.href = stream.url;
      row.target = "_blank";
      row.rel = "noopener noreferrer";
      row.setAttribute("aria-label", `${stream.talent || "配信者未設定"}：${stream.title || "配信タイトル未設定"}（YouTubeで開く）`);
    }
    return row;
  }

  if (liveStreams.length) {
    liveStreams.forEach((stream) => hololiveList.append(createStreamRow(stream)));
  } else {
    const emptyLive = document.createElement("div");
    emptyLive.className = "hololive-empty";
    emptyLive.textContent = "現在配信中のライバーはいません。";
    hololiveList.append(emptyLive);
  }

  if (upcomingStreams.length) {
    const upcomingHeading = document.createElement("div");
    upcomingHeading.className = "hololive-section-label";
    upcomingHeading.textContent = "UPCOMING";
    hololiveList.append(upcomingHeading);
    upcomingStreams.forEach((stream) => hololiveList.append(createStreamRow(stream)));
  }

  const originalRows = Array.from(hololiveList.children);
  hololiveList.dataset.loop = "false";
  requestAnimationFrame(() => {
    const originalHeight = hololiveList.scrollHeight;
    if (originalHeight > hololiveViewport.clientHeight + 2) {
      originalRows.forEach((row) => {
        hololiveList.append(row.cloneNode(true));
      });
      hololiveList.dataset.loop = "true";
    }
    startHololiveAutoScroll();
  });
}
let scrollFrameId = null;
let scrollStartFrameId = null;
let scrollGeneration = 0;
let scrollOffset = 0;

function startHololiveAutoScroll() {
  // Cancel pending starts and active frames. The generation guard also makes
  // callbacks already queued by rapid resize events harmless.
  scrollGeneration += 1;
  const generation = scrollGeneration;
  if (scrollFrameId !== null) cancelAnimationFrame(scrollFrameId);
  if (scrollStartFrameId !== null) cancelAnimationFrame(scrollStartFrameId);
  scrollFrameId = null;
  scrollStartFrameId = null;

  scrollStartFrameId = requestAnimationFrame(() => {
    scrollStartFrameId = null;
    if (generation !== scrollGeneration) return;
    if (hololiveList.dataset.loop !== "true") {
      scrollOffset = 0;
      hololiveList.style.transform = "translate3d(0, 0, 0)";
      return;
    }

    // The second half is a copy of the first, allowing a seamless upward loop.
    const cycleHeight = hololiveList.scrollHeight / 2;
    if (cycleHeight <= hololiveViewport.clientHeight + 2) {
      scrollOffset = 0;
      hololiveList.style.transform = "translate3d(0, 0, 0)";
      return;
    }

    scrollOffset %= cycleHeight;
    hololiveList.style.transform = `translate3d(0, ${-scrollOffset}px, 0)`;
    let previousTime = 0;
    const speed = 34;

    const tick = (now) => {
      if (generation !== scrollGeneration) return;
      if (!previousTime) previousTime = now;
      const elapsed = Math.min((now - previousTime) / 1000, 0.05);
      previousTime = now;

      scrollOffset = (scrollOffset + speed * elapsed) % cycleHeight;
      hololiveList.style.transform = `translate3d(0, ${-scrollOffset}px, 0)`;
      scrollFrameId = requestAnimationFrame(tick);
    };

    scrollFrameId = requestAnimationFrame(tick);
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

// NEXUS periodic full-page refresh (kiosk / always-on display)
(() => {
  const REFRESH_INTERVAL_MS = 5 * 60 * 1000;
  const OFFLINE_RETRY_MS = 60 * 1000;
  const countdownEl = document.getElementById("page-refresh-time");
  const countdownPanel = document.getElementById("page-refresh-countdown");
  let refreshDeadline = Date.now() + REFRESH_INTERVAL_MS;
  let retryTimer = null;
  let refreshRequested = false;

  function formatRemaining(milliseconds) {
    const totalSeconds = Math.max(0, Math.ceil(milliseconds / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return String(minutes).padStart(2, "0") + ":" + String(seconds).padStart(2, "0");
  }

  function requestRefresh() {
    if (refreshRequested) return;
    refreshRequested = true;
    window.location.reload();
  }

  function updateCountdown() {
    const remaining = refreshDeadline - Date.now();
    if (remaining > 0) {
      if (countdownEl) countdownEl.textContent = formatRemaining(remaining);
      return;
    }

    // Keep the dashboard visible until a connection is available.
    if (navigator.onLine) {
      requestRefresh();
      return;
    }

    if (countdownPanel) {
      countdownPanel.classList.add("is-waiting");
      countdownPanel.setAttribute("aria-label", "ネットワーク接続待ち");
    }
    if (countdownEl) countdownEl.textContent = "待機中";
    if (retryTimer === null) {
      retryTimer = window.setTimeout(() => {
        retryTimer = null;
        if (navigator.onLine) requestRefresh();
        else updateCountdown();
      }, OFFLINE_RETRY_MS);
    }
  }

  updateCountdown();
  window.setInterval(updateCountdown, 250);

  window.addEventListener("online", () => {
    if (Date.now() >= refreshDeadline) requestRefresh();
  });
})();


// NEXUS appearance follows the current operating-system/browser theme without a reload.
(() => {
  const preference = window.matchMedia("(prefers-color-scheme: dark)");
  const applyTheme = () => {
    const theme = preference.matches ? "dark" : "light";
    document.documentElement.dataset.theme = theme;
    const themeColor = document.querySelector('meta[name="theme-color"]');
    if (themeColor) themeColor.setAttribute("content", theme === "dark" ? "#080d19" : "#edf2f7");
  };
  applyTheme();
  if (preference.addEventListener) preference.addEventListener("change", applyTheme);
  else preference.addListener(applyTheme);
})();


// YouTube quick-access popover
(() => {
  const launcher = document.querySelector(".youtube-launcher");
  const trigger = launcher?.querySelector(".youtube-link");
  const menu = launcher?.querySelector("#youtube-menu");
  if (!launcher || !trigger || !menu) return;

  const closeMenu = () => {
    menu.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
  };

  const positionMenu = () => {
    const rect = trigger.getBoundingClientRect();
    menu.style.position = "fixed";
    menu.style.left = `${rect.left + rect.width / 2}px`;
    menu.style.top = `${Math.max(8, rect.top - menu.offsetHeight - 12)}px`;
    menu.style.bottom = "auto";
    menu.style.transform = "translateX(-50%)";
  };

  trigger.addEventListener("click", (event) => {
    event.stopPropagation();
    const shouldOpen = menu.hidden;
    menu.hidden = !shouldOpen;
    trigger.setAttribute("aria-expanded", String(shouldOpen));
    if (shouldOpen) requestAnimationFrame(positionMenu);
  });

  window.addEventListener("resize", () => {
    if (!menu.hidden) positionMenu();
  });
  window.addEventListener("scroll", () => {
    if (!menu.hidden) positionMenu();
  }, true);

  menu.addEventListener("click", (event) => event.stopPropagation());
  document.addEventListener("click", closeMenu);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenu();
      trigger.focus();
    }
  });
})();


// Horizontal page navigation: touch swipes use native scrolling and snap.
(() => {
  const pages = document.getElementById("app-pages");
  const dots = Array.from(document.querySelectorAll(".page-dot"));
  if (!pages || !dots.length) return;
  const setActivePage = () => {
    const pageIndex = Math.round(pages.scrollLeft / Math.max(1, pages.clientWidth));
    dots.forEach((dot, index) => {
      const active = index === pageIndex;
      dot.classList.toggle("is-active", active);
      if (active) dot.setAttribute("aria-current", "page");
      else dot.removeAttribute("aria-current");
    });
  };
  dots.forEach((dot) => dot.addEventListener("click", () => {
    const index = Number(dot.dataset.page);
    pages.scrollTo({ left: index * pages.clientWidth, behavior: "smooth" });
  }));
  pages.addEventListener("scroll", setActivePage, { passive: true });
  window.addEventListener("resize", setActivePage);
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    if (event.target instanceof HTMLElement && /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return;
    const current = Math.round(pages.scrollLeft / Math.max(1, pages.clientWidth));
    const next = Math.max(0, Math.min(dots.length - 1, current + (event.key === "ArrowRight" ? 1 : -1)));
    pages.scrollTo({ left: next * pages.clientWidth, behavior: "smooth" });
  });
})();
