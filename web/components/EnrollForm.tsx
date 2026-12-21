"use client";

import Link from "next/link";
import { enroll } from "@/app/courses/actions";
import { loginUrl } from "@/lib/courses";
import { useTask, Alert, Submit } from "./Form";

export default function EnrollForm({ id, path, guest, enrollment }: {
  id: string; path: string; guest?: boolean; enrollment?: number | string;
}) {
  const { pending, result, run } = useTask();
  if (guest) return <Link href={loginUrl(path)} className="btn">Записаться</Link>;
  return <form onSubmit={e => {
    e.preventDefault();
    if (enrollment && !window.confirm("Отменить запись на курс? Прогресс сохранится.")) return;
    run(() => enroll(id, enrollment ?? null, path));
  }}>
    <Submit pending={pending} secondary={!!enrollment}>{enrollment ? "Отменить запись" : "Записаться"}</Submit>
    <Alert text={result?.error} />
  </form>;
}
