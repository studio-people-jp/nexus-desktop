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
