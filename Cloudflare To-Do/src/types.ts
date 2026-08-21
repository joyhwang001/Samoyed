export interface Env {
  DB: D1Database;
  ASSETS: Fetcher;
  SAMOYED_TO_DO_API_KEY: string;
  SAMOYED_TIME_ZONE?: string;
}

export interface ToDo {
  title: string;
  description: string | null;
  schedule_date: string;
  starting_time: string;
  ending_time: string;
  started: boolean;
  finished: boolean;
}

export interface StoredToDo extends ToDo {
  id: number;
}

export type ErrorDetail = string | Record<string, unknown>;

export class AppError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: ErrorDetail,
  ) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
}
