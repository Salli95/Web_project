"use client";

import { Eye, EyeOff, ArrowRight } from "lucide-react";
import { useState } from "react";
import Link from "next/link";
import { authenticate } from "@/app/login/actions";
import { Submit, Alert, useTask } from "./Form";

export function Auth({ register, next, expired }: { register: boolean; next: string; expired: boolean }) {
  const [visible, show] = useState(false);
  const { run, pending, result } = useTask();
  const fields = result?.fields;
  return <form className="panel stack auth" onSubmit={e => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    run(() => authenticate(register, next, form));
  }}>
    <h1>{register ? "Регистрация" : "Вход в Курсор"}</h1>
    {expired && <p role="alert" className="notice">Сессия истекла. Войдите ещё раз.</p>}
    {register && <label>Имя<input name="name" autoComplete="name" required minLength={2} placeholder="Как к вам обращаться?" />
      <Alert text={fields?.name} /></label>}
    <label>Электронная почта<input name="email" type="email" autoComplete="email" required placeholder="name@example.com" />
      <Alert text={fields?.email} /></label>
    <label>Пароль
      <span className="password"><input type={visible ? "text" : "password"} name="password" required
        autoComplete={register ? "new-password" : "current-password"} minLength={register ? 15 : 1} maxLength={register ? 128 : undefined} />
        <button type="button" aria-label={visible ? "Скрыть пароль" : "Показать пароль"} onClick={() => show(!visible)}>
          {visible ? <EyeOff size={19}/> : <Eye size={19}/>}
        </button>
      </span>
      {register && <small>От 15 до 128 символов. Можно использовать пробелы.</small>}
      <Alert text={fields?.password} />
    </label>
    <Alert text={result?.error} />
    <Submit pending={pending}>{register ? "Создать аккаунт" : "Войти"} <ArrowRight size={18}/></Submit>
    <p>{register ? "Уже есть аккаунт?" : "Впервые здесь?"} <Link className="text-link"
      href={(register ? "/login" : "/register") + "?next=" + encodeURIComponent(next)}>{register ? "Войти" : "Зарегистрироваться"}</Link></p>
  </form>;
}
