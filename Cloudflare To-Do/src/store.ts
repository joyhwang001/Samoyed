import { AppError, type StoredToDo, type ToDo } from "./types";

const datePattern = /^\d{4}-\d{2}-\d{2}$/;
const timePattern = /^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/;
const itemFields = [
  "title",
  "description",
  "schedule_date",
  "starting_time",
  "ending_time",
  "started",
  "finished",
] as const;

type ItemField = (typeof itemFields)[number];

function validDate(value: string): boolean {
  if (!datePattern.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  return parsed.getUTCFullYear() === year
    && parsed.getUTCMonth() === month - 1
    && parsed.getUTCDate() === day;
}

function localClockSeconds(value: string): number {
  const [hours, minutes, seconds = "0"] = value.split(/[+:Z-]/, 3);
  return Number(hours) * 3600 + Number(minutes) * 60 + Number(seconds);
}

function requireString(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new AppError(422, `${field} must be a string`);
  }
  return value;
}

export function validateToDo(value: unknown): ToDo {
  if (typeof value !== "object" || value === null) {
    throw new AppError(422, "The to-do item must be an object");
  }
  const input = value as Record<string, unknown>;
  const title = requireString(input.title, "title");
  const scheduleDate = requireString(input.schedule_date, "schedule_date");
  const startingTime = requireString(input.starting_time, "starting_time");
  const endingTime = requireString(input.ending_time, "ending_time");
  const description = input.description ?? null;
  const started = input.started ?? false;
  const finished = input.finished ?? false;

  if (description !== null && typeof description !== "string") {
    throw new AppError(422, "description must be a string or null");
  }
  if (!validDate(scheduleDate)) {
    throw new AppError(422, "schedule_date must be a real date in YYYY-MM-DD format");
  }
  if (!timePattern.test(startingTime) || !timePattern.test(endingTime)) {
    throw new AppError(422, "starting_time and ending_time must include a UTC offset");
  }
  if (localClockSeconds(endingTime) <= localClockSeconds(startingTime)) {
    throw new AppError(422, "ending_time must be later than starting_time");
  }
  if (typeof started !== "boolean" || typeof finished !== "boolean") {
    throw new AppError(422, "started and finished must be booleans");
  }

  return {
    title,
    description,
    schedule_date: scheduleDate,
    starting_time: startingTime,
    ending_time: endingTime,
    started,
    finished,
  };
}

function rowToItem(row: Record<string, unknown>): StoredToDo {
  return {
    id: Number(row.id),
    title: String(row.title),
    description: row.description === null ? null : String(row.description),
    schedule_date: String(row.schedule_date),
    starting_time: String(row.starting_time),
    ending_time: String(row.ending_time),
    started: Boolean(row.started),
    finished: Boolean(row.finished),
  };
}

export function publicItem(item: StoredToDo): ToDo {
  const { id: _id, ...result } = item;
  return result;
}

export async function listItems(database: D1Database): Promise<ToDo[]> {
  const result = await database.prepare(
    "SELECT * FROM to_do_items ORDER BY id",
  ).all<Record<string, unknown>>();
  return result.results.map(rowToItem).map(publicItem);
}

export async function findItems(
  database: D1Database,
  title: string,
  scheduleDate?: string,
  startingTime?: string,
  endingTime?: string,
): Promise<StoredToDo[]> {
  const clauses = ["title = ? COLLATE NOCASE"];
  const values: string[] = [title];
  for (const [column, value] of [
    ["schedule_date", scheduleDate],
    ["starting_time", startingTime],
    ["ending_time", endingTime],
  ] as const) {
    if (value !== undefined) {
      clauses.push(`${column} = ?`);
      values.push(value);
    }
  }
  const result = await database.prepare(
    `SELECT * FROM to_do_items WHERE ${clauses.join(" AND ")} ORDER BY id`,
  ).bind(...values).all<Record<string, unknown>>();
  return result.results.map(rowToItem);
}

export async function resolveItem(
  database: D1Database,
  title: string,
  scheduleDate?: string,
  startingTime?: string,
  endingTime?: string,
): Promise<StoredToDo> {
  const matches = await findItems(
    database,
    title,
    scheduleDate,
    startingTime,
    endingTime,
  );
  if (matches.length === 0) {
    throw new AppError(404, "To-do item not found");
  }
  if (matches.length > 1) {
    throw new AppError(409, {
      message: "Multiple to-do items match. Ask the user which date or time they mean.",
      matches: matches.map(publicItem),
    });
  }
  return matches[0];
}

async function conflictingItem(
  database: D1Database,
  item: ToDo,
  excludingId?: number,
): Promise<StoredToDo | undefined> {
  const matches = await findItems(
    database,
    item.title,
    item.schedule_date,
    item.starting_time,
  );
  return matches.find(match => match.id !== excludingId);
}

export async function createItem(database: D1Database, value: unknown): Promise<ToDo> {
  const item = validateToDo(value);
  const existing = await conflictingItem(database, item);
  if (existing) {
    throw new AppError(409, {
      message: "An item with that title, schedule date, and starting time already exists. Ask the user whether to replace it.",
      existing_to_do: publicItem(existing),
    });
  }
  await database.prepare(
    `INSERT INTO to_do_items
      (title, description, schedule_date, starting_time, ending_time, started, finished)
      VALUES (?, ?, ?, ?, ?, ?, ?)`,
  ).bind(
    item.title,
    item.description,
    item.schedule_date,
    item.starting_time,
    item.ending_time,
    Number(item.started),
    Number(item.finished),
  ).run();
  return item;
}

export async function replaceItem(database: D1Database, value: unknown): Promise<ToDo> {
  const replacement = validateToDo(value);
  const existing = await resolveItem(
    database,
    replacement.title,
    replacement.schedule_date,
    replacement.starting_time,
  );
  const conflict = await conflictingItem(database, replacement, existing.id);
  if (conflict) {
    throw new AppError(409, {
      message: "The replacement conflicts with another item and was not applied.",
      existing_to_do: publicItem(conflict),
    });
  }
  await saveReplacement(database, existing.id, replacement);
  return replacement;
}

async function saveReplacement(
  database: D1Database,
  id: number,
  item: ToDo,
): Promise<void> {
  await database.prepare(
    `UPDATE to_do_items SET
      title = ?, description = ?, schedule_date = ?, starting_time = ?,
      ending_time = ?, started = ?, finished = ? WHERE id = ?`,
  ).bind(
    item.title,
    item.description,
    item.schedule_date,
    item.starting_time,
    item.ending_time,
    Number(item.started),
    Number(item.finished),
    id,
  ).run();
}

function replacementValue(field: ItemField, value: string): string | boolean | null {
  if (field === "started" || field === "finished") {
    if (value.toLowerCase() === "true") return true;
    if (value.toLowerCase() === "false") return false;
    throw new AppError(400, "Invalid boolean value");
  }
  if (field === "description" && value.toLowerCase() === "null") return null;
  return value;
}

export async function updateItem(
  database: D1Database,
  title: string,
  replacingField: string,
  replacingValueText: string,
  scheduleDate?: string,
  startingTime?: string,
  endingTime?: string,
): Promise<ToDo> {
  if (!itemFields.includes(replacingField as ItemField)) {
    throw new AppError(400, "Field not found in to-do item");
  }
  const existing = await resolveItem(
    database,
    title,
    scheduleDate,
    startingTime,
    endingTime,
  );
  const updated = validateToDo({
    ...publicItem(existing),
    [replacingField]: replacementValue(
      replacingField as ItemField,
      replacingValueText,
    ),
  });
  const conflict = await conflictingItem(database, updated, existing.id);
  if (conflict) {
    throw new AppError(409, {
      message: "This update would conflict with another item and was not applied.",
      existing_to_do: publicItem(conflict),
    });
  }
  await saveReplacement(database, existing.id, updated);
  return updated;
}

export async function deleteItem(
  database: D1Database,
  title: string,
  scheduleDate?: string,
  startingTime?: string,
  endingTime?: string,
): Promise<Record<string, string>> {
  const item = await resolveItem(
    database,
    title,
    scheduleDate,
    startingTime,
    endingTime,
  );
  await database.prepare("DELETE FROM to_do_items WHERE id = ?").bind(item.id).run();
  return {
    message: `'${item.title}' on ${item.schedule_date} at ${item.starting_time} was removed from the schedule.`,
  };
}
