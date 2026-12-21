"use client";

import { useState } from "react";
import { Sparkles, Search, MessageSquare, ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { ask, type Answer, type Mode } from "@/app/assistant/actions";
import { courseUrl, type Feedback } from "@/lib/courses";
import { useTask, Alert, Submit } from "./Form";

const modes = {
  recommend: { icon: Sparkles, name: "Рекомендации", label: "Что хотите изучить?", button: "Подобрать курсы",
    hint: "Хочу научиться создавать интерфейсы на React" },
  ask: { icon: MessageSquare, name: "Вопрос по каталогу", label: "Ваш вопрос", button: "Спросить",
    hint: "С какого курса начать изучение Python?" },
  search: { icon: Search, name: "Поиск по смыслу", label: "Тема или задача", button: "Найти курсы",
    hint: "Проектирование таблиц и связей между ними" },
};

export function Advisor({ mode }: { mode: Mode }) {
  const { icon: Icon, name, hint, button, label } = modes[mode];
  const [value, change] = useState("");
  const { pending, result, run } = useTask<Feedback & Partial<Answer>>();
  const search = mode === "search";
  return <section className="panel stack advisor">
    <div className="step"><Icon size={23}/></div>
    <h2>{name}</h2>
    <form className="stack" onSubmit={e => {
      e.preventDefault();
      run(() => ask(mode,value));
    }}>
      <label>{label}
        <input required minLength={search ? 2 : 3} maxLength={search ? 200 : 500} type={search ? "search" : "text"}
          placeholder={hint} value={value} disabled={pending} onChange={e => change(e.target.value)} />
        <Alert text={result?.fields?.[search ? "q" : mode === "ask" ? "question" : "interests"]}/>
      </label>
      <Submit pending={pending}>{pending ? "Ищу…" : button}</Submit>
    </form>
    <Alert text={result?.error}/>
    <div aria-live="polite" className="stack">
      {result?.mode === "mock" && <small>Демонстрационный режим</small>}
      {result?.answer && <p className="copy">{result.answer}</p>}
      {result?.hits?.length === 0 && !result.answer && <p>Ничего не найдено. Попробуйте другую формулировку.</p>}
      {mode === "ask" && !!result?.hits?.length && <strong>Источники</strong>}
      {result?.hits?.map(hit => <div className="hit" key={hit.courseId}>
        <Link className="text-link row" href={courseUrl(hit.courseId)}>{hit.title || hit.courseId}<ArrowUpRight size={16}/></Link>
        {hit.reason && <p>{hit.reason}</p>}
        {search && typeof hit.score === "number" && <small>Сходство · {Math.round(hit.score * 100)}%</small>}
      </div>)}
    </div>
  </section>;
}
