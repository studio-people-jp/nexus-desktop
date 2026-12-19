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
refreshButton.addEventListener("click", () => {
  refreshButton.animate(
    [{transform:"rotate(0deg)"},{transform:"rotate(360deg)"}],
    {duration:450,easing:"ease-out"}
  );
  document.querySelectorAll(".post-card").forEach((card, index) => {
    card.animate(
      [{opacity:.55,transform:"translateY(5px)"},{opacity:1,transform:"translateY(0)"}],
      {duration:350,delay:index*70,easing:"ease-out"}
    );
  });
});
