// Dark mode
document.getElementById("theme").addEventListener("click", () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
});

// Greeting and live clock
const clock = document.getElementById("clock");
if (clock) {
  const tick = () => {
    const now = new Date();
    const hour = now.getHours();
    document.getElementById("greeting").textContent =
      hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
    clock.textContent = now.toLocaleTimeString();
    document.getElementById("today").textContent =
      now.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  };
  tick();
  setInterval(tick, 1000);
}

// Count-up numbers
document.querySelectorAll("[data-count]").forEach((el) => {
  const target = Number(el.dataset.count);
  let step = 0;
  const timer = setInterval(() => {
    step += 1;
    el.textContent = Math.round((target * step) / 20);
    if (step === 20) clearInterval(timer);
  }, 30);
});

// Instant search (filters the rows already on the page)
const live = document.getElementById("live");
if (live) {
  live.addEventListener("input", () => {
    const text = live.value.toLowerCase();
    document.querySelectorAll(".searchable tr").forEach((row, i) => {
      if (i > 0) row.hidden = !row.textContent.toLowerCase().includes(text);
    });
  });
}

// Show password
document.querySelectorAll(".show-password").forEach((box) => {
  box.addEventListener("change", () => {
    box.form.querySelectorAll('input[name$="password"]').forEach((input) => {
      input.type = box.checked ? "text" : "password";
    });
  });
});

// Messages fade away
setTimeout(() => document.querySelectorAll(".flash.success").forEach((el) => el.remove()), 4000);
