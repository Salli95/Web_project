"use client";

import { useRouter } from "next/navigation";
import { ArrowDownWideNarrow, ChevronDown, ChevronLeft, ChevronRight, LoaderCircle, Search, X } from "lucide-react";
import { useTransition } from "react";
import { levels, count } from "@/lib/courses";

type Options = Record<string, string>;
function Select({ label, name, options, value, change, children }: {
  label: string; name: string; options: Options; value: string; change: (v: string) => void; children?: React.ReactNode;
}) {
  return <label className="select"><span className="sr-only">{label}</span>{children}
    <select name={name} value={value} onChange={e => change(e.target.value)}>
      {Object.entries(options).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
    </select>
    <ChevronDown size={16} aria-hidden/>
  </label>;
}

export function CatalogControls({ query, total, size, artwork, children }: {
  query: string; total: number | null; size: number; artwork: React.ReactNode; children: React.ReactNode;
}) {
  const params = new URLSearchParams(query);
  const page = Number(params.get("page"));
  const limit = Number(params.get("page_size"));
  const pages = total === null ? null : Math.ceil(total / limit);
  const router = useRouter();
  const [pending, start] = useTransition();
  function navigate(key: string, value: string) {
    const next = new URLSearchParams(query);
    if (key !== "page") next.delete("page");
    if (value) next.set(key, value);
    else next.delete(key);
    start(() => router.push(key === "reset" ? "/courses" : "/courses?" + next, { scroll: key === "page" }));
  }
  const filtered = ["q", "level", "is_elective"].some(key => params.has(key));
  return <div aria-busy={pending}>
    <section className="hero">
      <div><h1>Каталог курсов</h1>
        <p>От первой строки кода до собственных приложений</p>
        <form key={query} className="search" role="search" onSubmit={e => {
          e.preventDefault();
          navigate("q", String(new FormData(e.currentTarget).get("q") || "").trim());
        }}>
          <label htmlFor="search" className="sr-only">Название курса</label>
          <Search size={21} aria-hidden/>
          <input id="search" name="q" type="search" maxLength={120} defaultValue={params.get("q") || ""} placeholder="Поиск по названию" />
          <button type="submit" disabled={pending} className="btn">{pending ? <LoaderCircle size={18} className="animate-spin"/> : "Найти"}</button>
        </form>
      </div>
      {artwork}
    </section>
    <div className="filters">
      <Select name="level" label="Уровень" value={params.get("level") || ""} options={{ "": "Все уровни", ...levels }}
        change={v => navigate("level",v)} />
      <Select name="is_elective" label="Тип курса" value={params.get("is_elective") || ""}
        options={{ "": "Все типы", true: "Факультативные", false: "Обязательные" }} change={v => navigate("is_elective",v)} />
      {filtered && <button className="text-link row" onClick={() => navigate("reset","")}><X size={15}/>Сбросить</button>}
      <span className="result-count" aria-live="polite">{total !== null && count(total,"курс","курса","курсов")}</span>
      <Select name="sort" label="Сортировка" value={params.get("sort") || "popular"}
        options={{ popular: "По популярности", title: "По названию" }} change={v => navigate("sort",v)}>
        <ArrowDownWideNarrow size={17} aria-hidden/>
      </Select>
    </div>
    <div className={pending ? "fading" : ""}>{children}</div>
    <div className="pagination">
      <Select name="page_size" label="Курсов на странице" value={String(limit)}
        options={{6:"По 6",12:"По 12",24:"По 24",48:"По 48",100:"По 100"}} change={v => navigate("page_size",v)} />
      <button className="icon-btn" aria-label="Предыдущая страница" disabled={pending || page === 1}
        onClick={() => navigate("page",String(page-1))}><ChevronLeft/></button>
      <span>Страница {page}{pages ? " из " + pages : ""}</span>
      <button className="icon-btn" aria-label="Следующая страница" disabled={pending || (pages === null ? size < limit : page >= pages)}
        onClick={() => navigate("page",String(page+1))}><ChevronRight/></button>
    </div>
  </div>;
}
