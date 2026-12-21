import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { classroom, optional } from "@/lib/data";
import { allPages, api } from "@/lib/api";
import { pageData } from "@/lib/dal";
import { courseUrl, type Lesson, type Comment } from "@/lib/courses";
import { LessonPlayer } from "@/components/LessonPlayer";
import { Back } from "@/components/Common";
import { Comments } from "@/components/Comments";
import EnrollForm from "@/components/EnrollForm";

export default async function LessonPage({ params }: { params: Promise<{id: string; lessonId: string}> }) {
  const { id, lessonId } = await params;
  const key = Number(lessonId);
  if (!Number.isSafeInteger(key) || key < 1) notFound();
  const { course, user, lessons, enrollment, progress } = await classroom(id,key);
  const index = lessons.findIndex(l => l.id === key);
  if (index < 0 || !user) notFound();
  const back = <Back href={courseUrl(id)}>{course.title}</Back>;
  const path = courseUrl(id,key);
  const admin = user.role === "admin";
  if (!admin && !enrollment && !lessons[index].isPreview) {
    return <>{back}<section className="empty"><h1>Нужна запись</h1><p>Запишитесь на курс, чтобы открыть урок «{lessons[index].title}».</p>
      <EnrollForm id={id} path={path}/></section></>;
  }
  const [lesson, comments] = await pageData(Promise.all([
    api<Lesson>("/lessons/" + key), optional(allPages<Comment>("/lessons/" + key + "/comments"), null),
  ]), path);
  if (lesson.courseId && lesson.courseId !== id) notFound();
  const prev = lessons[index-1], next = lessons[index+1];
  return <div className="reader stack">{back}
    <div><small>Урок {index+1} из {lessons.length}{lesson.isPreview && " · Превью"}</small><h1>{lesson.title}</h1></div>
    <LessonPlayer key={key} id={id} lesson={key} done={!!progress?.completedLessonIds?.includes(key)} canComplete={!!enrollment}/>
    <p className="copy">{lesson.description}</p>
    {!admin && !enrollment && <EnrollForm id={id} path={path}/>}
    <div className="spread">
      {prev ? <Link className="btn secondary" href={courseUrl(id,prev.id)}><ArrowLeft size={16}/>Предыдущий урок</Link> : <span/>}
      <Link className="btn secondary" href={courseUrl(id,next?.id)}>{next ? "Следующий урок" : "К программе"}<ArrowRight size={16}/></Link>
    </div>
    <Comments key={key} id={id} lesson={key} student={user.studentId} admin={admin} items={comments}/>
  </div>;
}
