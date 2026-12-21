"use server";

import { redirect } from "next/navigation";
import { api, ApiError, feedback } from "@/lib/api";
import { currentUser } from "@/lib/dal";
import { saveToken } from "@/lib/session";
import { safePath, type Feedback } from "@/lib/courses";

export async function authenticate(register: boolean, next: string, form: FormData): Promise<Feedback> {
  const email = String(form.get("email") || "").trim().toLowerCase();
  const name = String(form.get("name") || "").trim();
  const password = String(form.get("password") || "");
  const fields: Record<string, string> = {};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) fields.email = "Введите корректную почту.";
  if (!password) fields.password = "Введите пароль.";
  if (register && [...name].length < 2) fields.name = "Введите хотя бы 2 символа.";
  if (register && ([...password].length < 15 || [...password].length > 128)) fields.password = "От 15 до 128 символов.";
  if (Object.keys(fields).length) return { fields, error: "Проверьте поля формы." };
  try {
    if (await currentUser()) redirect("/my-courses");
    type Token = { access_token?: string; accessToken?: string };
    const created = register ? await api<Token>("/auth/register", {
      method: "POST", body: JSON.stringify({ name, email, password }),
    }, false) : null;
    const token = created?.access_token || created?.accessToken ||
      (await api<Token>("/auth/login", {
        method: "POST", body: new URLSearchParams({ username: email, password }),
      }, false)).access_token;
    if (!token) throw new ApiError(502);
    await saveToken(token, Number(process.env.ACCESS_TOKEN_MINUTES || 15) * 60);
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return { error: "Неверная почта или пароль." };
    return feedback(e);
  }
  redirect(safePath(next));
}
