import Link from "next/link";
import { Check, LockKeyhole, Play, ArrowRight } from "lucide-react";
import { classroom, optional, favorites } from "@/lib/data";
import { pageData } from "@/lib/dal";
import { api } from "@/lib/api";
import { courseUrl, duration, count, levels, loginUrl, type Course } from "@/lib/courses";
import { ProgressBar, Back } from "@/components/Common";
import { Counters } from "@/components/LikeButton";
import { Favorite } from "@/components/Favorite";
import EnrollForm from "@/components/EnrollForm";
import { Cover } from "@/components/Artwork";

export default async function Detail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { course, lessons, enrollment, progress, user } = await classroom(id);
  const path = courseUrl(id);
  const [saved, similar] = await pageData(Promise.all([
    optional(favorites(), []),
    optional(api<(Course | { courseId: string; title: string })[]>(path + "/similar?limit=4", {}, false), null),
  ]), path);
  const admin = user?.role === "admin";
  const canStudy = !!enrollment || admin;
  const next = progress?.nextLessonId || lessons[0]?.id;
  return <>
    <Back/>
    <div className="detail">
      <section className="stack">
        <div className="row">
          <span className="badge">{levels[course.level]}</span>
          <span className="meta">{course.isElective ? "Факультатив" : "Обязательный"}</span>
          <span className="meta">{count(course.credits, "кредит","кредита","кредитов")}</span>
        </div>
        <h1>{course.title}</h1>
        <p className="copy">{course.description}</p>
        <Counters key={id + ":" + course.likes + ":" + course.enrolledCount} id={id}
          initial={{ likes: course.likes, enrolled: course.enrolledCount ?? 0 }} guest={!user}/>
      </section>
      <aside className="panel stack">
        <Cover id={id}/>
        <div className="row">
          {!admin && <EnrollForm id={id} path={path} guest={!user} enrollment={enrollment?.id}/>}
          {!admin && <Favorite id={id} guest={!user} saved={saved.some(f => f.id === id)}/>}
          {admin && <Link className="btn secondary" href={"/admin" + path + "/lessons"}>Управлять уроками</Link>}
        </div>
        {progress && <ProgressBar progress={progress}/>}
        {canStudy && next && <Link className="btn" href={courseUrl(id, next)}><Play size={17}/>
          {progress?.percent === 100 ? "Повторить" : progress?.completedLessons ? "Продолжить" : "Начать"}</Link>}
      </aside>
      <section className="stack">
        <div className="spread"><h2>Программа курса</h2>
          <small>{count(lessons.length,"урок","урока","уроков")} · {duration(lessons.reduce((a,b)=> a+b.durationSeconds,0))}</small></div>
        {!lessons.length && <p className="notice">Пока нет опубликованных уроков.</p>}
        <ol className="lesson-list">
          {lessons.map((lesson,i) => {
            const done = progress?.completedLessonIds?.includes(lesson.id);
            const open = canStudy || (user && lesson.isPreview);
            const url = courseUrl(id, lesson.id);
            return <li key={lesson.id}>
              <Link href={user ? url : loginUrl(url)}>
                <span className={"step" + (done ? " done" : "")}>{done ? <Check size={17}/> : i+1}</span>
                <span>{lesson.title}
                  {done ? <small>Пройден</small> : lesson.isPreview ? <small>Превью</small> : null}</span>
                <small>{duration(lesson.durationSeconds)}</small>
                {open ? <Play size={17} aria-label="Открыть"/> : <LockKeyhole size={17} aria-label="Закрыт"/>}
              </Link>
            </li>;
          })}
        </ol>
      </section>
    </div>
    {similar !== null && <section className="stack related"><h2>Похожие курсы</h2>
      {!similar.length && <p>Других курсов на эту тему пока нет.</p>}
      <div className="related-grid">{similar.map(item => {
        const key = "courseId" in item ? item.courseId : item.id;
        return <Link key={key} href={courseUrl(key)} className="panel spread">{item.title}<ArrowRight size={18}/></Link>;
      })}</div>
    </section>}
  </>;
}
