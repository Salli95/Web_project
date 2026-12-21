"use client";

import { useState, useTransition } from "react";
import { LoaderCircle } from "lucide-react";
import type { Feedback } from "@/lib/courses";

export function useTask<T extends Feedback = Feedback>() {
  const [pending, start] = useTransition();
  const [result, set] = useState<T>();
  function run(task: () => Promise<T>, success?: (result: T) => void) {
    set(undefined);
    start(async () => {
      try {
        const result = await task();
        set(result);
        if (result.ok) success?.(result);
      } catch {
        set({ error: "Нет ответа от сервера. Проверьте подключение и повторите." } as T);
      }
    });
  }
  return { pending, result, run };
}

export function Alert({ text }: { text?: string }) {
  return text ? <span className="alert" role="alert">{text}</span> : null;
}

export function Submit({ pending, children, secondary = false }: {
  pending: boolean; children: React.ReactNode; secondary?: boolean;
}) {
  return <button type="submit" className={secondary ? "btn secondary" : "btn"} disabled={pending}>
    {pending && <LoaderCircle className="animate-spin" size={17} aria-hidden />} {children}
  </button>;
}
