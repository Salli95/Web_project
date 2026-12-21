"use server";

import { revalidatePath } from "next/cache";
import { api, ApiError } from "@/lib/api";
import { action } from "@/lib/dal";
import { validSlug, levels, type Lesson } from "@/lib/courses";

function value(form: FormData, name: string) {
  return String(form.get(name) ?? "").trim();
}
function positive(id: number) {
  if (!Number.isSafeInteger(id) || id <= 0) throw new ApiError(422);
  return id;
}
function invalidate() {
  revalidatePath("/admin/courses", "layout");
  revalidatePath("/courses", "layout");
  revalidatePath("/");
  revalidatePath("/my-courses");
  revalidatePath("/favorites");
}
function common(form: FormData) {
  const title = value(form,"title"), description = value(form,"description");
  const fields: Record<string,string> = {};
  if ([...title].length < 3 || [...title].length > 120) fields.title = "Название должно содержать от 3 до 120 символов.";
  if ([...description].length > 2000) fields.description = "Не больше 2000 символов.";
  return { title, description, fields };
}
function check(fields: Record<string,string>) {
  if (Object.keys(fields).length) throw new ApiError(422, { errors:
    Object.entries(fields).map(([field,message]) => ({ field, message })) });
}

export async function saveCourse(original: string | null, form: FormData) {
  return action("/admin/courses", "admin", async () => {
    const { fields, title, description } = common(form);
    const id = original ?? value(form, "id");
    const credits = Number(value(form,"credits")), level = value(form,"level");
    if (!validSlug(id)) fields.id = "До 64 символов. Строчные латинские буквы, цифры и дефисы между словами.";
    if (!Number.isInteger(credits) || credits <= 0) fields.credits = "Укажите целое число больше нуля.";
    if (!Object.hasOwn(levels,level)) fields.level = "Выберите уровень.";
    check(fields);
    await api(original ? "/courses/" + id : "/courses", {
      method: original ? "PUT" : "POST",
      body: JSON.stringify({ ...(!original && { id }), title, description, credits, level, isElective: form.has("isElective") }),
    });
    invalidate();
    return {};
  });
}

export async function deleteCourse(id: string) {
  return action("/admin/courses", "admin", async () => {
    if (!validSlug(id)) throw new ApiError(422);
    await api("/courses/" + id, { method: "DELETE" });
    invalidate();
    return {};
  });
}

export async function saveLesson(course: string, lesson: number | null, form: FormData) {
  return action("/admin/courses/" + course + "/lessons", "admin", async () => {
    if (!validSlug(course)) throw new ApiError(422);
    const { fields, title, description } = common(form);
    const minutes = Number(value(form,"minutes")), seconds = Number(value(form,"seconds"));
    const durationSeconds = minutes * 60 + seconds;
    const position = value(form,"position") ? Number(value(form,"position")) : undefined;
    if (!Number.isInteger(minutes) || minutes < 0 || !Number.isInteger(seconds) || seconds < 0 || seconds >= 60 ||
        durationSeconds < 1 || durationSeconds > 21600) fields.durationSeconds = "Длительность от 1 секунды до 6 часов.";
    if ((lesson !== null && position === undefined) || (position !== undefined && (!Number.isInteger(position) || position < 1)))
      fields.position = "Укажите порядковый номер от 1.";
    check(fields);
    const item = await api<Lesson>(lesson === null ? "/courses/" + course + "/lessons" : "/lessons/" + positive(lesson), {
      method: lesson === null ? "POST" : "PUT",
      body: JSON.stringify({ title, description, position, durationSeconds, isPreview: form.has("isPreview") }),
    });
    invalidate();
    return { id: item.id };
  });
}

export async function deleteLesson(course: string, lesson: number) {
  return action("/admin/courses/" + course + "/lessons", "admin", async () => {
    if (!validSlug(course)) throw new ApiError(422);
    await api("/lessons/" + positive(lesson), { method: "DELETE" });
    invalidate();
    return {};
  });
}

export async function readLesson(course: string, lesson: number) {
  return action("/admin/courses/" + course + "/lessons", "admin", async () => {
    if (!validSlug(course)) throw new ApiError(422);
    const item = await api<Lesson>("/lessons/" + positive(lesson));
    return { description: item.description ?? "" };
  });
}
