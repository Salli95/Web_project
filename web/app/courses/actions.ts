"use server";

import { revalidatePath } from "next/cache";
import { api, ApiError } from "@/lib/api";
import { action } from "@/lib/dal";
import { courseUrl, validSlug, safePath } from "@/lib/courses";

function idOf(value: unknown) {
  const id = Number(value);
  if (!Number.isSafeInteger(id) || id < 1) throw new ApiError(422);
  return id;
}
function coursePath(id: string) {
  if (!validSlug(id)) throw new ApiError(422);
  return courseUrl(id);
}

export async function like(id: string) {
  return action(coursePath(id), "any", async () => {
    const data = await api<{ likes: number }>(coursePath(id) + "/like", { method: "POST" });
    return { likes: data.likes };
  });
}

export async function enroll(id: string, enrollment: string | number | null, next: string) {
  return action(safePath(next), "student", async user => {
    const path = coursePath(id);
    if (!user.studentId) throw new ApiError(403);
    if (enrollment !== null) {
      await api("/enrollments/" + idOf(enrollment), { method: "DELETE" });
    } else {
      await api("/enrollments", { method: "POST", body: JSON.stringify({ courseId: id, studentId: user.studentId }) });
    }
    revalidatePath(path, "layout");
    revalidatePath("/my-courses");
    return {};
  });
}

export async function complete(id: string, lesson: number, completed: boolean) {
  const path = coursePath(id);
  return action(courseUrl(id, idOf(lesson)), "student", async () => {
    if (typeof completed !== "boolean") throw new ApiError(422);
    await api("/lessons/" + idOf(lesson) + "/progress", { method: "PUT", body: JSON.stringify({ completed }) });
    revalidatePath(path, "layout");
    revalidatePath("/my-courses");
    return {};
  });
}

export async function setFavorite(id: string, saved: boolean, next: string) {
  return action(safePath(next), "student", async () => {
    if (!validSlug(id) || typeof saved !== "boolean") throw new ApiError(422);
    await api("/favorites/" + id, { method: saved ? "PUT" : "DELETE" });
    revalidatePath("/favorites");
    revalidatePath(coursePath(id));
    revalidatePath("/courses");
    return {};
  });
}

export async function comment(id: string, lesson: number, value: string | number) {
  const path = courseUrl(id, idOf(lesson));
  const remove = typeof value === "number";
  return action(path, remove ? "any" : "student", async () => {
    if (!validSlug(id)) throw new ApiError(422);
    if (remove) {
      await api("/comments/" + idOf(value), { method: "DELETE" });
    } else {
      if (typeof value !== "string" || !value.trim() || [...value.trim()].length > 1000) throw new ApiError(422);
      await api("/lessons/" + idOf(lesson) + "/comments", { method: "POST", body: JSON.stringify({ text: value.trim() }) });
    }
    revalidatePath(path);
    return {};
  });
}

export async function ticket(id: string) {
  return action(coursePath(id), "any", async () => {
    const result = await api<{ ticket: string }>("/ws/ticket", { method: "POST" });
    return { ticket: result.ticket };
  });
}
