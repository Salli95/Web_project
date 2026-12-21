import "server-only";
import { cache } from "react";
import { notFound, redirect } from "next/navigation";
import { api, ApiError, feedback } from "./api";
import { loginUrl, safePath, type Feedback } from "./courses";
import { readToken } from "./session";

export type CurrentUser = { id: number; email: string; studentId: number | null; role: "student" | "admin" };

export const currentUser = cache(async () => {
  if (!(await readToken())) return null;
  try {
    return await api<CurrentUser>("/me");
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null;
    throw e;
  }
});

export async function verifySession(next: string) {
  const user = await currentUser();
  if (!user) redirect(loginUrl(safePath(next), Boolean(await readToken())));
  return user;
}

export async function pageData<T>(promise: Promise<T>, next: string) {
  try {
    return await promise;
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) redirect(loginUrl(next, true));
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export async function action<T extends object = Feedback>(
  path: string, role: CurrentUser["role"] | "any",
  run: (user: CurrentUser) => Promise<T>,
): Promise<Feedback & Partial<T>> {
  try {
    const user = await verifySession(path);
    if (role !== "any" && role !== user.role) throw new ApiError(403);
    return { ok: true, ...await run(user) };
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) redirect(loginUrl(safePath(path), true));
    return feedback(e) as Feedback & Partial<T>;
  }
}
