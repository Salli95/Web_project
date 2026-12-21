"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import { comment } from "@/app/courses/actions";
import type { Comment } from "@/lib/courses";
import { Alert, Submit, useTask } from "./Form";

export function Comments({ id, lesson, student, admin, items }: {
  id: string; lesson: number; student: number | null; admin: boolean; items: Comment[] | null;
}) {
  const [text, change] = useState("");
  const { pending, result, run } = useTask();
  return <section className="panel stack">
    <h2>Комментарии</h2>
    {items === null ? <Alert text="Обсуждение временно недоступно."/> : <>
      {!admin && <form className="stack" onSubmit={e => {
        e.preventDefault();
        run(() => comment(id, lesson, text), () => change(""));
      }}>
        <label>Ваш комментарий<textarea rows={3} value={text} required maxLength={1000} onChange={e => change(e.target.value)}/>
          <Alert text={result?.fields?.text}/></label>
        <div className="spread"><small>{text.length} / 1000</small>
          <Submit pending={pending || !text.trim()}>Отправить</Submit></div>
      </form>}
      <Alert text={result?.error}/>
      {!items.length && <p>Пока никто не оставил комментарий.</p>}
      {items.map(item => <article key={item.id} className="comment">
        <div className="spread"><strong>{item.studentName || item.authorName || "Студент"}</strong>
          <small>{new Date(item.createdAt).toLocaleString("ru-RU")}</small>
          {(admin || item.studentId === student) && <button className="icon-btn" aria-label="Удалить комментарий"
            disabled={pending} onClick={() => {
              if (confirm("Удалить комментарий?")) run(() => comment(id,lesson,item.id));
            }}><Trash2/></button>}</div>
        <p className="copy">{item.text}</p>
      </article>)}
    </>}
  </section>;
}
