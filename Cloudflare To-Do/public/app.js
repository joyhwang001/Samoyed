const keyName = "samoyed-to-do-api-key";
const moodPrefix = "samoyed-mood-";

const lockScreen = document.querySelector("#lock-screen");
const planner = document.querySelector("#planner");
const unlockForm = document.querySelector("#unlock-form");
const unlockError = document.querySelector("#unlock-error");
const apiKeyInput = document.querySelector("#api-key");
const weekStrip = document.querySelector("#week-strip");
const taskList = document.querySelector("#task-list");
const emptyState = document.querySelector("#empty-state");
const taskDialog = document.querySelector("#task-dialog");
const taskForm = document.querySelector("#task-form");
const taskError = document.querySelector("#task-error");
const toast = document.querySelector("#toast");

let selectedDate = startOfDay(new Date());
let allItems = [];
let toastTimer;

function startOfDay(date) {
  const result = new Date(date);
  result.setHours(0, 0, 0, 0);
  return result;
}

function dateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function sameDay(left, right) {
  return dateKey(left) === dateKey(right);
}

function showToast(message) {
  clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.add("visible");
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 2300);
}

function detailMessage(payload, fallback) {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message;
  return fallback;
}

async function apiRequest(path, options = {}) {
  const apiKey = localStorage.getItem(keyName);
  const headers = new Headers(options.headers || {});
  if (apiKey) headers.set("X-API-Key", apiKey);
  if (options.body) headers.set("Content-Type", "application/json");

  const response = await fetch(path, { ...options, headers });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(detailMessage(payload, `Request failed (${response.status})`));
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

function showLock(message = "") {
  planner.hidden = true;
  lockScreen.hidden = false;
  unlockError.textContent = message;
  apiKeyInput.focus();
}

function showPlanner() {
  lockScreen.hidden = true;
  planner.hidden = false;
}

async function loadItems({ quiet = false } = {}) {
  try {
    allItems = await apiRequest("/to_do/");
    showPlanner();
    render();
  } catch (error) {
    if (error.status === 401 || error.status === 503) {
      localStorage.removeItem(keyName);
      showLock("That key did not open the notebook.");
      return;
    }
    if (!quiet) showLock("The schedule could not be reached. Try again in a moment.");
  }
}

function renderHeader() {
  document.querySelector("#month-label").textContent = selectedDate
    .toLocaleDateString(undefined, { month: "long", year: "numeric" })
    .toUpperCase();
  document.querySelector("#day-heading").textContent = selectedDate
    .toLocaleDateString(undefined, { weekday: "long", day: "numeric" });

  const today = startOfDay(new Date());
  const dayDifference = Math.round((selectedDate - today) / 86400000);
  document.querySelector("#schedule-title").textContent =
    dayDifference === 0 ? "Today" : dayDifference === 1 ? "Tomorrow" :
    dayDifference === -1 ? "Yesterday" : selectedDate.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function renderWeek() {
  weekStrip.replaceChildren();
  const firstDay = new Date(selectedDate);
  firstDay.setDate(firstDay.getDate() - firstDay.getDay());

  for (let offset = 0; offset < 7; offset += 1) {
    const date = new Date(firstDay);
    date.setDate(firstDay.getDate() + offset);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "day-button";
    if (sameDay(date, selectedDate)) button.classList.add("selected");
    if (sameDay(date, new Date())) button.classList.add("today");
    button.setAttribute("aria-label", date.toLocaleDateString(undefined, { dateStyle: "full" }));
    button.innerHTML = `<span class="weekday">${date.toLocaleDateString(undefined, { weekday: "narrow" })}</span><span class="date-number">${date.getDate()}</span>`;
    button.addEventListener("click", () => {
      selectedDate = startOfDay(date);
      render();
    });
    weekStrip.append(button);
  }
}

function timeLabel(item) {
  const format = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
  const start = new Date(`${item.schedule_date}T${item.starting_time}`);
  const end = new Date(`${item.schedule_date}T${item.ending_time}`);
  return `${format.format(start)} — ${format.format(end)}`;
}

function stateMark(item) {
  if (item.finished) return "✓";
  if (item.started) return "◐";
  return "○";
}

function itemSelector(item) {
  return new URLSearchParams({
    title: item.title,
    schedule_date: item.schedule_date,
    starting_time: item.starting_time,
  });
}

async function toggleFinished(item) {
  const params = itemSelector(item);
  params.set("replacing_field", "finished");
  params.set("replacing_value", String(!item.finished));
  try {
    await apiRequest(`/update_to_do/?${params}`, { method: "PATCH" });
    await loadItems();
    showToast(item.finished ? "Put back on the list" : "Nicely done");
  } catch (error) {
    showToast(error.message);
  }
}

async function deleteItem(item) {
  if (!window.confirm(`Remove “${item.title}” from your day?`)) return;
  try {
    await apiRequest(`/delete_to_do/?${itemSelector(item)}`, { method: "DELETE" });
    await loadItems();
    showToast("Removed from the page");
  } catch (error) {
    showToast(error.message);
  }
}

function renderTasks() {
  taskList.replaceChildren();
  const items = allItems
    .filter(item => item.schedule_date === dateKey(selectedDate))
    .sort((left, right) => left.starting_time.localeCompare(right.starting_time));

  emptyState.hidden = items.length !== 0;
  for (const item of items) {
    const row = document.createElement("article");
    row.className = `task-row${item.finished ? " finished" : ""}`;

    const state = document.createElement("button");
    state.type = "button";
    state.className = "state-button";
    state.textContent = stateMark(item);
    state.setAttribute("aria-label", item.finished ? `Mark ${item.title} unfinished` : `Mark ${item.title} finished`);
    state.addEventListener("click", () => toggleFinished(item));

    const copy = document.createElement("div");
    copy.className = "task-copy";
    const title = document.createElement("p");
    title.className = "task-title";
    title.textContent = item.title;
    const time = document.createElement("p");
    time.className = "task-time";
    time.textContent = timeLabel(item);
    copy.append(title, time);
    if (item.description) {
      const description = document.createElement("p");
      description.className = "task-description";
      description.textContent = item.description;
      copy.append(description);
    }

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "delete-button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Delete ${item.title}`);
    remove.addEventListener("click", () => deleteItem(item));
    row.append(state, copy, remove);
    taskList.append(row);
  }
}

function renderMood() {
  const savedMood = localStorage.getItem(`${moodPrefix}${dateKey(selectedDate)}`);
  document.querySelectorAll("[data-mood]").forEach(button => {
    button.classList.toggle("selected", button.dataset.mood === savedMood);
  });
}

function render() {
  renderHeader();
  renderWeek();
  renderTasks();
  renderMood();
}

function toLocalInputValue(date) {
  const offsetDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return offsetDate.toISOString().slice(0, 16);
}

function timezoneAwareClockTime(date) {
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absoluteOffset = Math.abs(offsetMinutes);
  const offsetHours = String(Math.floor(absoluteOffset / 60)).padStart(2, "0");
  const offsetRemainder = String(absoluteOffset % 60).padStart(2, "0");
  return `${hours}:${minutes}:00${sign}${offsetHours}:${offsetRemainder}`;
}

function openTaskDialog() {
  taskForm.reset();
  taskError.textContent = "";
  const now = new Date();
  const start = new Date(selectedDate);
  if (sameDay(selectedDate, now)) {
    start.setHours(now.getHours(), Math.ceil(now.getMinutes() / 30) * 30, 0, 0);
  } else {
    start.setHours(9, 0, 0, 0);
  }
  const end = new Date(start.getTime() + 30 * 60000);
  taskForm.elements.starting_time.value = toLocalInputValue(start);
  taskForm.elements.ending_time.value = toLocalInputValue(end);
  taskDialog.showModal();
  taskForm.elements.title.focus();
}

unlockForm.addEventListener("submit", async event => {
  event.preventDefault();
  localStorage.setItem(keyName, apiKeyInput.value.trim());
  unlockError.textContent = "";
  await loadItems();
});

taskForm.addEventListener("submit", async event => {
  event.preventDefault();
  taskError.textContent = "";
  const form = new FormData(taskForm);
  const startingTime = new Date(form.get("starting_time"));
  const endingTime = new Date(form.get("ending_time"));
  const scheduleDate = String(form.get("starting_time")).slice(0, 10);
  const endingDate = String(form.get("ending_time")).slice(0, 10);
  if (endingDate !== scheduleDate) {
    taskError.textContent = "A to-do currently needs to start and end on the same date.";
    return;
  }
  if (endingTime <= startingTime) {
    taskError.textContent = "The ending time needs to be after the starting time.";
    return;
  }

  const item = {
    title: form.get("title").trim(),
    description: form.get("description").trim() || null,
    schedule_date: scheduleDate,
    starting_time: timezoneAwareClockTime(startingTime),
    ending_time: timezoneAwareClockTime(endingTime),
    started: false,
    finished: false,
  };

  try {
    await apiRequest("/make_to_do", { method: "POST", body: JSON.stringify(item) });
  } catch (error) {
    if (error.status === 409 && window.confirm(`${error.message}\n\nReplace the existing item?`)) {
      await apiRequest("/replace_to_do/", { method: "PUT", body: JSON.stringify(item) });
    } else {
      taskError.textContent = error.message;
      return;
    }
  }

  taskDialog.close();
  selectedDate = startOfDay(startingTime);
  await loadItems();
  showToast("Added to your day");
});

document.querySelector("#add-button").addEventListener("click", openTaskDialog);
document.querySelector("#empty-add-button").addEventListener("click", openTaskDialog);
document.querySelector("#previous-week").addEventListener("click", () => {
  selectedDate.setDate(selectedDate.getDate() - 7);
  selectedDate = startOfDay(selectedDate);
  render();
});
document.querySelector("#next-week").addEventListener("click", () => {
  selectedDate.setDate(selectedDate.getDate() + 7);
  selectedDate = startOfDay(selectedDate);
  render();
});
document.querySelector("#close-dialog").addEventListener("click", () => taskDialog.close());
document.querySelector("#lock-button").addEventListener("click", () => {
  localStorage.removeItem(keyName);
  apiKeyInput.value = "";
  showLock();
});

document.querySelector("#mood-picker").addEventListener("click", event => {
  const button = event.target.closest("[data-mood]");
  if (!button) return;
  localStorage.setItem(`${moodPrefix}${dateKey(selectedDate)}`, button.dataset.mood);
  renderMood();
});

if (localStorage.getItem(keyName)) {
  loadItems();
} else {
  showLock();
}

setInterval(() => {
  if (!planner.hidden && document.visibilityState === "visible") {
    loadItems({ quiet: true });
  }
}, 4000);

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && !planner.hidden) {
    loadItems({ quiet: true });
  }
});
