import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";

import {
  createItem,
  deleteItem,
  listItems,
  publicItem,
  replaceItem,
  resolveItem,
  updateItem,
} from "./store";
import { AppError, type Env } from "./types";

const dateSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).describe("Date in YYYY-MM-DD format");
const timeSchema = z.string()
  .regex(/^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/)
  .describe("Clock time including a UTC offset, such as 17:00:00+09:00");
const selectorSchema = {
  title: z.string(),
  schedule_date: dateSchema.optional(),
  starting_time: timeSchema.optional(),
  ending_time: timeSchema.optional(),
};
const fullItemSchema = {
  title: z.string(),
  description: z.string().nullable().optional(),
  schedule_date: dateSchema,
  starting_time: timeSchema,
  ending_time: timeSchema,
  started: z.boolean().optional(),
  finished: z.boolean().optional(),
};

function localDate(timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const value = Object.fromEntries(parts.map(part => [part.type, part.value]));
  return `${value.year}-${value.month}-${value.day}`;
}

function defaultEndingTime(startingTime: string): string {
  const match = startingTime.match(
    /^(\d{2}):(\d{2})(?::(\d{2})(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/,
  );
  if (!match) throw new AppError(422, "starting_time must include a UTC offset");

  const [, hours, minutes, seconds = "00", fraction = "", offset] = match;
  const totalSeconds = Number(hours) * 3600 + Number(minutes) * 60 + Number(seconds) + 300;
  if (totalSeconds >= 86400) {
    throw new AppError(
      422,
      "ending_time is required when the five-minute default would cross midnight",
    );
  }

  const endingHours = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
  const endingMinutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
  const endingSeconds = String(totalSeconds % 60).padStart(2, "0");
  return `${endingHours}:${endingMinutes}:${endingSeconds}${fraction}${offset}`;
}

function toolResult(value: unknown) {
  return {
    content: [{ type: "text" as const, text: JSON.stringify(value) }],
  };
}

async function runTool(operation: () => Promise<unknown>) {
  try {
    return toolResult(await operation());
  } catch (error) {
    const detail = error instanceof AppError ? error.detail : "Unexpected server error";
    return {
      ...toolResult({ detail }),
      isError: true,
    };
  }
}

function createServer(env: Env): McpServer {
  const server = new McpServer(
    { name: "Samoyed To-Do List", version: "1.0.0" },
    {
      instructions: (
        "Create, find, update, replace, and delete the user's scheduled to-do items. "
        + "If a lookup is ambiguous, show the matches and ask which one the user means. "
        + "Confirm destructive replacements and deletions with the user."
      ),
    },
  );

  server.registerTool(
    "create_in_to_do",
    {
      description: (
        "Create a scheduled to-do item. If the user does not specify an ending time "
        + "or duration, omit ending_time and the server will make the item five minutes long. "
        + "The date defaults to today in the user's configured timezone."
      ),
      inputSchema: z.object({
        ...fullItemSchema,
        schedule_date: dateSchema.optional(),
        ending_time: timeSchema.optional().describe(
          "Explicit ending time. Omit this when the user did not specify an end or duration; the server defaults to five minutes.",
        ),
      }),
    },
    async input => runTool(() => createItem(env.DB, {
      ...input,
      description: input.description ?? null,
      schedule_date: input.schedule_date ?? localDate(env.SAMOYED_TIME_ZONE ?? "Asia/Seoul"),
      ending_time: input.ending_time ?? defaultEndingTime(input.starting_time),
      started: input.started ?? false,
      finished: input.finished ?? false,
    })),
  );

  server.registerTool(
    "list_to_do",
    {
      description: "List every current scheduled to-do item.",
      inputSchema: z.object({}),
      annotations: { readOnlyHint: true },
    },
    async () => runTool(() => listItems(env.DB)),
  );

  server.registerTool(
    "get_from_to_do",
    {
      description: "Find one to-do by title and, when needed, date or time.",
      inputSchema: z.object(selectorSchema),
      annotations: { readOnlyHint: true },
    },
    async input => runTool(async () => publicItem(await resolveItem(
      env.DB,
      input.title,
      input.schedule_date,
      input.starting_time,
      input.ending_time,
    ))),
  );

  server.registerTool(
    "replace_in_to_do",
    {
      description: "Replace an item having the same title, date, and starting time after user confirmation.",
      inputSchema: z.object(fullItemSchema),
      annotations: { destructiveHint: true },
    },
    async input => runTool(() => replaceItem(env.DB, {
      ...input,
      description: input.description ?? null,
      started: input.started ?? false,
      finished: input.finished ?? false,
    })),
  );

  server.registerTool(
    "update_in_to_do",
    {
      description: "Change one field of a uniquely identified to-do item.",
      inputSchema: z.object({
        ...selectorSchema,
        replacing_field: z.enum([
          "title",
          "description",
          "schedule_date",
          "starting_time",
          "ending_time",
          "started",
          "finished",
        ]),
        replacing_value: z.string(),
      }),
      annotations: { idempotentHint: true },
    },
    async input => runTool(() => updateItem(
      env.DB,
      input.title,
      input.replacing_field,
      input.replacing_value,
      input.schedule_date,
      input.starting_time,
      input.ending_time,
    )),
  );

  server.registerTool(
    "delete_from_to_do",
    {
      description: "Delete a uniquely identified to-do item after user confirmation.",
      inputSchema: z.object(selectorSchema),
      annotations: { destructiveHint: true },
    },
    async input => runTool(() => deleteItem(
      env.DB,
      input.title,
      input.schedule_date,
      input.starting_time,
      input.ending_time,
    )),
  );

  return server;
}

function authorized(request: Request, env: Env): boolean {
  const secret = env.SAMOYED_TO_DO_API_KEY;
  if (!secret) return false;
  return request.headers.get("X-API-Key") === secret
    || request.headers.get("Authorization") === `Bearer ${secret}`;
}

function json(value: unknown, status = 200): Response {
  return Response.json(value, { status });
}

function requiredParameter(url: URL, name: string): string {
  const value = url.searchParams.get(name);
  if (value === null) throw new AppError(422, `${name} is required`);
  return value;
}

function optionalParameter(url: URL, name: string): string | undefined {
  return url.searchParams.get(name) ?? undefined;
}

async function apiResponse(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  try {
    if (url.pathname === "/to_do/" && request.method === "GET") {
      return json(await listItems(env.DB));
    }
    if (url.pathname === "/make_to_do" && request.method === "POST") {
      return json(await createItem(env.DB, await request.json()));
    }
    if (url.pathname === "/replace_to_do/" && request.method === "PUT") {
      return json(await replaceItem(env.DB, await request.json()));
    }
    if (url.pathname === "/get_to_do/" && request.method === "GET") {
      return json(publicItem(await resolveItem(
        env.DB,
        requiredParameter(url, "title"),
        optionalParameter(url, "schedule_date"),
        optionalParameter(url, "starting_time"),
        optionalParameter(url, "ending_time"),
      )));
    }
    if (url.pathname === "/update_to_do/" && request.method === "PATCH") {
      return json(await updateItem(
        env.DB,
        requiredParameter(url, "title"),
        requiredParameter(url, "replacing_field"),
        requiredParameter(url, "replacing_value"),
        optionalParameter(url, "schedule_date"),
        optionalParameter(url, "starting_time"),
        optionalParameter(url, "ending_time"),
      ));
    }
    if (url.pathname === "/delete_to_do/" && request.method === "DELETE") {
      return json(await deleteItem(
        env.DB,
        requiredParameter(url, "title"),
        optionalParameter(url, "schedule_date"),
        optionalParameter(url, "starting_time"),
        optionalParameter(url, "ending_time"),
      ));
    }
    return json({ detail: "Not found" }, 404);
  } catch (error) {
    if (error instanceof AppError) return json({ detail: error.detail }, error.status);
    return json({ detail: "Unexpected server error" }, 500);
  }
}

async function assetResponse(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  if (url.pathname.startsWith("/static/")) {
    url.pathname = url.pathname.slice("/static".length);
    return env.ASSETS.fetch(new Request(url, request));
  }
  return env.ASSETS.fetch(request);
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/health") return json({ status: "ok" });

    if (url.pathname === "/mcp") {
      if (!authorized(request, env)) {
        return new Response("Unauthorized", {
          status: 401,
          headers: { "WWW-Authenticate": "Bearer" },
        });
      }
      const handler = createMcpHandler(() => createServer(env));
      return handler(request, env, ctx);
    }

    const apiPaths = new Set([
      "/to_do/",
      "/make_to_do",
      "/replace_to_do/",
      "/get_to_do/",
      "/update_to_do/",
      "/delete_to_do/",
    ]);
    if (apiPaths.has(url.pathname)) {
      if (!authorized(request, env)) return json({ detail: "Invalid or missing API key" }, 401);
      return apiResponse(request, env);
    }

    return assetResponse(request, env);
  },
} satisfies ExportedHandler<Env>;
