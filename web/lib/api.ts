import "server-only";
import { readToken } from "./session";
import type { Feedback } from "./courses";

export const API_URL = (process.env.API_URL || "http://localhost:8000").replace(/\/$/, "");

type Problem = { type?: string; detail?: string; errors?: { field: string; message: string }[] };
const messages: Record<string, string> = {
  "email-taken": "Эта почта уже зарегистрирована.",
  "already-enrolled": "Вы уже записаны на этот курс.",
  "course-id-taken": "Такой адрес уже занят.",
  "course-has-enrollments": "Нельзя удалить курс, пока на него записаны студенты.",
  "ai-unavailable": "Помощник сейчас недоступен. Попробуйте позже.",
  "ai-bad-response": "Не удалось составить ответ. Попробуйте изменить запрос.",
};
export class ApiError extends Error {
  constructor(readonly status: number, readonly problem: Problem = {}, retry?: string | null) {
    const code = problem.type?.split("/").pop() || "";
    const fallback: Record<number, string> = {
      401: "Сессия истекла. Войдите ещё раз.",
      403: "Недостаточно прав.",
      404: "Данные не найдены.",
      409: "Данные изменились. Обновите страницу.",
      413: "Файл превышает допустимый размер.",
      415: "Выберите видео в формате MP4 или WebM.",
      422: "Проверьте заполненные поля.",
      429: "Слишком много запросов. " + (Number(retry) > 0 ? "Повторите через " + Number(retry) + " с." : "Попробуйте позже."),
    };
    super(messages[code] || fallback[status] || "Не удалось связаться с сервером. Попробуйте ещё раз.");
  }
}

export function feedback(e: unknown): Feedback {
  if (!(e instanceof ApiError)) throw e; // Preserve Next.js redirects and notFound().
  const fields: Record<string, string> = {};
  if (Array.isArray(e.problem.errors)) {
    for (const { field, message } of e.problem.errors) {
      const key = String(field).split(".").pop()!.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase());
      fields[key === "username" ? "email" : key] = message;
    }
  }
  if (e.problem.type?.endsWith("email-taken")) fields.email = e.message;
  if (e.problem.type?.endsWith("course-id-taken")) fields.id = e.message;
  return { error: e.message, fields };
}

export async function request(path: string, init: RequestInit = {}, auth = true) {
  const headers = new Headers(init.headers);
  if (auth) {
    const token = await readToken();
    if (!token) throw new ApiError(401);
    headers.set("Authorization", "Bearer " + token);
  }
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  let res: Response;
  // Course writes can await an embedding. An answer can need retrieval and two generations.
  const courseWrite = path.startsWith("/courses") && ["POST","PUT"].includes(init.method ?? "");
  const timeout = path.startsWith("/ai/") ? 120000 : path.startsWith("/search?") || courseWrite ? 25000 : 12000;
  try {
    res = await fetch(API_URL + path, {
      ...init, headers, redirect: "error", cache: "no-store",
      signal: init.signal ?? AbortSignal.timeout(timeout),
    });
  } catch {
    throw new ApiError(503);
  }
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw new ApiError(res.status, problem || {}, res.headers.get("Retry-After"));
  }
  return res;
}

export async function api<T>(path: string, init?: RequestInit, auth = true): Promise<T> {
  const res = await request(path, init, auth);
  if (res.status === 204) return undefined as T;
  return res.json().catch(() => { throw new ApiError(502); });
}

// These screens need the entire list, including enrollments beyond the first page.
export async function allPages<T>(path: string, auth = true): Promise<T[]> {
  const items: T[] = [];
  const size = 100;
  for (let page = 1; ; page++) {
    const batch = await api<T[]>(`${path}?page=${page}&page_size=${size}`, {}, auth);
    if (!Array.isArray(batch)) throw new ApiError(502);
    items.push(...batch);
    if (batch.length < size) return items;
  }
}
