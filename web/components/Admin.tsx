"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Pencil, Plus, Trash2, X, Upload } from "lucide-react";
import { levels, courseUrl, duration, slug, loginUrl, type Course, type Lesson, type Feedback } from "@/lib/courses";
import { saveCourse, deleteCourse, saveLesson, deleteLesson, readLesson } from "@/app/admin/courses/actions";
import { Alert, Submit, useTask } from "./Form";
import { Button } from "./ui/button";

function Editor({ title, close, children }: { title: string; close: () => void; children: React.ReactNode }) {
  return <dialog className="panel editor" ref={el => {
    if (el && !el.open) el.showModal();
  }} onCancel={close} aria-label={title}>
    <div className="spread"><h2>{title}</h2>
      <button className="icon-btn" onClick={close} aria-label="Закрыть"><X/></button></div>
    {children}
  </dialog>;
}

function TextFields({ item, fields }: { item: Partial<Course | Lesson>; fields?: Record<string,string> }) {
  return <>
    <label>Название<input required name="title" minLength={3} maxLength={120} defaultValue={item.title}/>
      <Alert text={fields?.title}/></label>
    <label>Описание<textarea name="description" rows={4} maxLength={2000} defaultValue={item.description}/>
      <Alert text={fields?.description}/></label>
  </>;
}

function Actions({ edit, remove, pending, title }: { edit: () => void; remove: () => void; pending: boolean; title: string }) {
  return <div className="row">
    <button className="icon-btn" disabled={pending} onClick={edit} aria-label={"Изменить " + title}><Pencil/></button>
    <button className="icon-btn danger" disabled={pending} onClick={remove} aria-label={"Удалить " + title}><Trash2/></button>
  </div>;
}

export function CourseTable({ courses }: { courses: Course[] }) {
  const [editing, edit] = useState<Partial<Course>>();
  const remove = useTask(), save = useTask();
  const [fresh, setFresh] = useState(true);
  function open(item: Partial<Course>) { setFresh(true); edit(item); }
  const fields = fresh ? undefined : save.result?.fields;
  return <>
    <div className="spread"><h1>Управление курсами</h1>
      <Button className="btn" onClick={() => open({})}><Plus/>Добавить курс</Button></div>
    <Alert text={remove.result?.error}/>
    {courses.length === 0 ? <p className="notice">Добавьте первый курс, затем создайте уроки.</p> :
    <div className="table-wrap"><table>
      <thead><tr><th>Название</th><th>Уровень</th><th>Программа</th><th>Действия</th></tr></thead>
      <tbody>{courses.map(c => <tr key={c.id}>
        <td><Link href={courseUrl(c.id)}>{c.title}</Link><small>{c.id}</small></td>
        <td>{levels[c.level]}</td>
        <td><Link className="row text-link" href={"/admin" + courseUrl(c.id) + "/lessons"}>Уроки ({c.lessonsCount ?? 0})<ArrowRight size={15}/></Link></td>
        <td><Actions pending={remove.pending} title={c.title} edit={() => open(c)} remove={() => {
          if (confirm(`Удалить курс «${c.title}» вместе с уроками и видео?`)) remove.run(() => deleteCourse(c.id));
        }}/></td>
      </tr>)}</tbody>
    </table></div>}
    {editing && <Editor title={editing.id ? "Изменить курс" : "Новый курс"} close={() => edit(undefined)}>
      <form className="stack" onSubmit={e => {
        e.preventDefault();
        setFresh(false);
        const form = new FormData(e.currentTarget);
        save.run(() => saveCourse(editing.id ?? null,form), () => edit(undefined));
      }}>
        <label>Адрес курса<input name="id" required maxLength={64} pattern={slug.source} defaultValue={editing.id}
          placeholder="web-design" disabled={!!editing.id}/><Alert text={fields?.id}/></label>
        <TextFields item={editing} fields={fields}/>
        <div className="split">
          <label>Уровень<select name="level" defaultValue={editing.level}>
            {Object.entries(levels).map(([key,value]) => <option value={key} key={key}>{value}</option>)}
          </select><Alert text={fields?.level}/></label>
          <label>Кредиты<input type="number" required min={1} name="credits" defaultValue={editing.credits ?? 1}/>
            <Alert text={fields?.credits}/></label>
        </div>
        <label className="check"><input type="checkbox" name="isElective" defaultChecked={editing.isElective}/>Факультатив</label>
        <Alert text={fresh ? undefined : save.result?.error}/>
        <Submit pending={save.pending}>Сохранить курс</Submit>
      </form>
    </Editor>}
  </>;
}

function VideoUpload({ lesson, limit }: { lesson: Lesson; limit: number }) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [message, show] = useState("");
  const [progress, update] = useState<number>();
  const busy = progress !== undefined;
  const label = lesson.hasVideo ? "Заменить видео" : "Загрузить видео";
  function send(file: File) {
    show("");
    if (file.size > limit * 1024 * 1024) return show("Файл больше " + limit + " МБ.");
    if (!file.size || !/\.(mp4|webm)$/i.test(file.name)) return show("Выберите непустой файл MP4 или WebM.");
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", `/web-api/lessons/${lesson.id}/video`);
    xhr.upload.onprogress = e => { if (e.lengthComputable) update(Math.round(100 * e.loaded / e.total)); };
    xhr.responseType = "json";
    xhr.onload = () => {
      if (xhr.status === 401) return router.push(loginUrl(location.pathname,true));
      if (xhr.status >= 200 && xhr.status < 300) return router.refresh();
      const errors: Record<number,string> = {
        403: "Недостаточно прав.", 413: "Файл превышает лимит сервера.", 415: "Формат не поддерживается. Выберите MP4 или WebM.",
      };
      show(errors[xhr.status] || xhr.response?.errors?.[0]?.message || "Загрузка не удалась. Попробуйте снова.");
    };
    xhr.onerror = () => show("Соединение прервано. Повторите загрузку.");
    xhr.onloadend = () => update(undefined);
    update(0);
    xhr.send(file);
  }

  return <div className="upload">
    <label className="sr-only">{label} для урока {lesson.title}
      <input ref={input} type="file" accept=".mp4,.webm,video/mp4,video/webm" tabIndex={-1} disabled={busy}
        onChange={e => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) send(file);
        }}/>
    </label>
    <button className="text-link row" disabled={busy} onClick={() => input.current?.click()}>
      <Upload size={15}/>{busy ? "Загрузка " + progress + "%" : label}
    </button>
    {busy && <progress max={100} value={progress} aria-label="Загрузка видео"/>}
    <Alert text={message}/>
  </div>;
}

export function LessonTable({ course, lessons, limit }: { course: Course; lessons: Lesson[]; limit: number }) {
  const [editing, edit] = useState<Partial<Lesson>>();
  const [fresh, setFresh] = useState(true);
  const save = useTask<Feedback & { id?: number }>(), remove = useTask(), read = useTask<Feedback & { description?: string }>();
  function open(item: Partial<Lesson>) { setFresh(true); edit(item); }
  const fields = fresh ? undefined : save.result?.fields;
  return <>
    <div className="spread"><h1>Уроки курса</h1>
      <Button className="btn" onClick={() => open({})}><Plus/>Добавить урок</Button></div>
    <h2>{course.title}</h2>
    <p className="notice">Сначала сохраните урок, затем загрузите видео MP4 или WebM до {limit} МБ. Черновики видите только вы.</p>
    <Alert text={remove.result?.error || read.result?.error}/>
    {!lessons.length ? <p>Здесь пока нет уроков. Добавьте первый урок.</p> :
    <div className="table-wrap"><table className="lessons">
      <thead><tr><th>№</th><th>Урок</th><th>Длительность</th><th>Видео</th><th>Действия</th></tr></thead>
      <tbody>{lessons.map(item => <tr key={item.id}>
        <td>{item.position}</td>
        <td>{item.hasVideo ? <Link href={courseUrl(course.id,item.id)}>{item.title}</Link> : item.title}
          <small>{item.isPreview ? "Превью" : "По записи"}</small></td>
        <td>{duration(item.durationSeconds)}</td>
        <td><small>{item.hasVideo ? `${item.videoType?.toUpperCase()} · ${Math.ceil((item.videoSize || 0)/1024)} КБ` : "Черновик · нет видео"}</small>
          <VideoUpload lesson={item} limit={limit}/></td>
        <td><Actions pending={remove.pending || read.pending} title={item.title} edit={() => {
          if (item.description !== undefined) return open(item);
          read.run(() => readLesson(course.id,item.id), data => open({...item,description:data.description}));
        }} remove={() => {
          if (confirm(`Удалить урок «${item.title}», его видео и отметки о прохождении?`))
            remove.run(() => deleteLesson(course.id,item.id));
        }}/></td>
      </tr>)}</tbody>
    </table></div>}
    {editing && <Editor title={editing.id ? "Изменить урок" : "Новый урок"} close={() => edit(undefined)}>
      <form className="stack" onSubmit={e => {
        e.preventDefault();
        setFresh(false);
        const form = new FormData(e.currentTarget);
        save.run(() => saveLesson(course.id, editing.id ?? null, form), () => edit(undefined));
      }}>
        <TextFields item={editing} fields={fields}/>
        <label>Порядок<input type="number" min={1} name="position" placeholder="В конец программы"
          defaultValue={editing.position} required={!!editing.id}/><Alert text={fields?.position}/></label>
        <div className="split">
          <label>Минуты<input type="number" required min={0} max={360} name="minutes" defaultValue={Math.floor((editing.durationSeconds || 0)/60)}/></label>
          <label>Секунды<input type="number" required min={0} max={59} name="seconds" defaultValue={(editing.durationSeconds || 0)%60}/></label>
        </div>
        <Alert text={fields?.durationSeconds}/>
        <label className="check"><input type="checkbox" name="isPreview" defaultChecked={editing.isPreview}/>Превью без записи</label>
        <Alert text={fresh ? undefined : save.result?.error}/>
        <Submit pending={save.pending}>{editing.id ? "Сохранить" : "Создать черновик"}</Submit>
      </form>
    </Editor>}
  </>;
}
