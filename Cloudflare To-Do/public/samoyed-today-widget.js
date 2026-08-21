// Displays today's Samoyed to-dos in a large Scriptable Home Screen widget.
// icon-color: deep-gray; icon-glyph: list-check;

const API_URL = "https://samoyed-to-do.everythingisdeliciousyumyum.workers.dev";
const KEYCHAIN_NAME = "samoyed-to-do-api-key";
const CACHE_FILE = "samoyed-today-widget-cache.json";
const MAX_VISIBLE_ITEMS = 5;

const COLORS = {
  paper: new Color("#f5f1e8"),
  ink: new Color("#34322f"),
  softInk: new Color("#777169"),
  line: new Color("#565149", 0.13),
  accent: new Color("#d88572"),
  accentSoft: new Color("#f1d8cd"),
};

function handwrittenFont(size, bold = false) {
  return new Font(bold ? "ChalkboardSE-Bold" : "ChalkboardSE-Regular", size);
}

function dateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatTime(scheduleDate, clockTime) {
  const value = new Date(`${scheduleDate}T${clockTime}`);
  if (Number.isNaN(value.getTime())) return clockTime.slice(0, 5);
  const formatter = new DateFormatter();
  formatter.useNoDateStyle();
  formatter.useShortTimeStyle();
  return formatter.string(value);
}

function paperBackground() {
  const canvas = new DrawContext();
  canvas.size = new Size(650, 650);
  canvas.opaque = true;
  canvas.respectScreenScale = true;
  canvas.setFillColor(COLORS.paper);
  canvas.fillRect(new Rect(0, 0, 650, 650));
  canvas.setFillColor(COLORS.line);
  for (let y = 10; y < 650; y += 24) {
    for (let x = 10; x < 650; x += 24) {
      canvas.fillEllipse(new Rect(x, y, 2.2, 2.2));
    }
  }
  return canvas.getImage();
}

async function getApiKey() {
  if (Keychain.contains(KEYCHAIN_NAME)) return Keychain.get(KEYCHAIN_NAME);
  if (config.runsInWidget) return null;

  const prompt = new Alert();
  prompt.title = "Connect Samoyed";
  prompt.message = "Paste the same API key you use to unlock the to-do website. It will be stored in your iPhone Keychain.";
  prompt.addSecureTextField("API key");
  prompt.addAction("Save");
  prompt.addCancelAction("Cancel");
  const choice = await prompt.presentAlert();
  if (choice === -1) return null;

  const key = prompt.textFieldValue(0).trim();
  if (!key) throw new Error("No API key was entered.");
  Keychain.set(KEYCHAIN_NAME, key);
  return key;
}

function cachePath() {
  const files = FileManager.local();
  return files.joinPath(files.libraryDirectory(), CACHE_FILE);
}

function readCache() {
  const files = FileManager.local();
  const path = cachePath();
  if (!files.fileExists(path)) return null;
  try {
    return JSON.parse(files.readString(path));
  } catch (_) {
    return null;
  }
}

function writeCache(items) {
  FileManager.local().writeString(cachePath(), JSON.stringify(items));
}

async function loadItems(apiKey) {
  const request = new Request(`${API_URL}/to_do/`);
  request.headers = { "X-API-Key": apiKey };
  request.timeoutInterval = 12;
  try {
    const items = await request.loadJSON();
    const status = request.response ? request.response.statusCode : 200;
    if (status === 401) {
      Keychain.remove(KEYCHAIN_NAME);
      throw new Error("The saved API key was rejected. Open this script to reconnect it.");
    }
    if (status < 200 || status >= 300 || !Array.isArray(items)) {
      throw new Error(`The to-do server returned ${status}.`);
    }
    writeCache(items);
    return { items, cached: false };
  } catch (error) {
    const cachedItems = readCache();
    if (cachedItems) return { items: cachedItems, cached: true };
    throw error;
  }
}

function addHeader(widget) {
  const header = widget.addStack();
  header.centerAlignContent();

  const labels = header.addStack();
  labels.layoutVertically();
  labels.spacing = 0;

  const note = labels.addText("things to do");
  note.font = handwrittenFont(15);
  note.textColor = COLORS.accent;

  const title = labels.addText("Today");
  title.font = handwrittenFont(31, true);
  title.textColor = COLORS.ink;

  header.addSpacer();

  const addButton = header.addStack();
  addButton.size = new Size(47, 47);
  addButton.cornerRadius = 24;
  addButton.borderWidth = 1.5;
  addButton.borderColor = COLORS.ink;
  addButton.backgroundColor = new Color("#faf7ef", 0.85);
  addButton.centerAlignContent();
  addButton.url = API_URL;
  addButton.addSpacer();
  const plus = addButton.addText("+");
  plus.font = Font.lightSystemFont(31);
  plus.textColor = COLORS.ink;
  addButton.addSpacer();
}

function addRule(widget) {
  const line = widget.addStack();
  line.size = new Size(0, 1);
  line.backgroundColor = COLORS.line;
}

function addItem(widget, item) {
  const row = widget.addStack();
  row.centerAlignContent();
  row.spacing = 9;
  row.url = API_URL;

  const mark = SFSymbol.named(item.finished ? "checkmark.circle.fill" : "circle");
  mark.applyFont(Font.regularSystemFont(23));
  const markImage = row.addImage(mark.image);
  markImage.imageSize = new Size(23, 23);
  markImage.tintColor = item.finished ? COLORS.accent : COLORS.ink;

  const copy = row.addStack();
  copy.layoutVertically();
  copy.spacing = 1;

  const title = copy.addText(item.title);
  title.font = handwrittenFont(17, true);
  title.textColor = item.finished ? COLORS.softInk : COLORS.ink;
  title.lineLimit = 1;
  title.minimumScaleFactor = 0.72;

  const start = formatTime(item.schedule_date, item.starting_time);
  const end = formatTime(item.schedule_date, item.ending_time);
  const time = copy.addText(`${start} — ${end}`);
  time.font = Font.regularRoundedSystemFont(11.5);
  time.textColor = COLORS.softInk;
  time.lineLimit = 1;
}

function addEmptyState(widget) {
  widget.addSpacer();
  const cloud = SFSymbol.named("cloud.fill");
  cloud.applyFont(Font.regularSystemFont(27));
  const image = widget.addImage(cloud.image);
  image.imageSize = new Size(34, 24);
  image.tintColor = COLORS.softInk;
  image.centerAlignImage();
  widget.addSpacer(8);
  const empty = widget.addText("Nothing written here yet.");
  empty.font = handwrittenFont(16);
  empty.textColor = COLORS.softInk;
  empty.centerAlignText();
  widget.addSpacer();
}

function buildWidget(items, cached = false, message = null) {
  const widget = new ListWidget();
  widget.backgroundImage = paperBackground();
  widget.setPadding(18, 18, 16, 18);
  widget.spacing = 0;
  widget.url = API_URL;
  widget.refreshAfterDate = new Date(Date.now() + 10 * 60 * 1000);

  addHeader(widget);
  widget.addSpacer(12);

  if (message) {
    widget.addSpacer();
    const error = widget.addText(message);
    error.font = handwrittenFont(16);
    error.textColor = COLORS.softInk;
    error.centerAlignText();
    widget.addSpacer();
    return widget;
  }

  if (items.length === 0) {
    addEmptyState(widget);
    return widget;
  }

  const visible = items.slice(0, MAX_VISIBLE_ITEMS);
  visible.forEach((item, index) => {
    addItem(widget, item);
    if (index < visible.length - 1) {
      widget.addSpacer(6);
      addRule(widget);
      widget.addSpacer(6);
    }
  });

  const remaining = items.length - visible.length;
  if (remaining > 0 || cached) {
    widget.addSpacer();
    const footerParts = [];
    if (remaining > 0) footerParts.push(`+ ${remaining} more`);
    if (cached) footerParts.push("last saved copy");
    const footer = widget.addText(footerParts.join("  ·  "));
    footer.font = Font.regularRoundedSystemFont(9.5);
    footer.textColor = COLORS.softInk;
    footer.rightAlignText();
  }

  return widget;
}

let widget;
try {
  const apiKey = await getApiKey();
  if (!apiKey) {
    widget = buildWidget([], false, "Open the Samoyed Today script once to connect it.");
  } else {
    const result = await loadItems(apiKey);
    const today = dateKey(new Date());
    const todaysItems = result.items
      .filter(item => item.schedule_date === today)
      .sort((left, right) => left.starting_time.localeCompare(right.starting_time));
    widget = buildWidget(todaysItems, result.cached);
  }
} catch (error) {
  widget = buildWidget([], false, error.message || "The schedule could not be reached.");
}

Script.setWidget(widget);
if (!config.runsInWidget) await widget.presentLarge();
Script.complete();
