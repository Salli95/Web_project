"use client";

import { useRef, useState } from "react";
import { Check, RotateCcw, RotateCw } from "lucide-react";
import { complete } from "@/app/courses/actions";
import { Alert, useTask } from "./Form";

export function LessonPlayer({ id, lesson, done, canComplete }: {
  id: string; lesson: number; done: boolean; canComplete: boolean;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const { pending, result, run } = useTask();
  const [error, setError] = useState(false);
  function skip(by: number) {
    const video = ref.current;
    if (video && Number.isFinite(video.duration))
      video.currentTime = Math.max(0, Math.min(video.duration, video.currentTime + by));
  }
  return <div className="stack">
    <video ref={ref} controls playsInline preload="metadata" src={`/web-api/lessons/${lesson}/video`}
      onError={() => setError(true)} onLoadedMetadata={() => setError(false)} aria-label="Видеоурок"/>
    {error && <div className="row">
      <Alert text="Не удалось загрузить видео. Проверьте подключение и срок действия сессии."/>
      <button className="text-link" onClick={() => window.location.reload()}>Повторить</button>
    </div>}
    <div className="spread">
      <div className="row">
        <button className="btn secondary" aria-label="Назад на 10 секунд" onClick={() => skip(-10)}><RotateCcw size={16}/>10 с</button>
        <button className="btn secondary" aria-label="Вперёд на 10 секунд" onClick={() => skip(10)}>10 с<RotateCw size={16}/></button>
      </div>
      {canComplete && <button className={done ? "btn success" : "btn"} aria-pressed={done} disabled={pending}
        onClick={() => run(() => complete(id, lesson, !done))}><Check size={18}/>{done ? "Пройден" : "Отметить пройденным"}</button>}
    </div>
    <Alert text={result?.error}/>
  </div>;
}
