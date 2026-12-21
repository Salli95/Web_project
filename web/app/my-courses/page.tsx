import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { pageData, verifySession } from "@/lib/dal";
import { myCourses } from "@/lib/data";
import { courseUrl } from "@/lib/courses";
import { Cover } from "@/components/Artwork";
import EnrollForm from "@/components/EnrollForm";
import { ProgressBar, Empty } from "@/components/Common";

export const metadata = { title: "Мои курсы" };
export default async function Mine() {
  const user = await verifySession("/my-courses");
  if (user.role === "admin") return <Empty title="Кабинет администратора" message="Здесь можно перейти к редактированию курсов и уроков."
    label="Управление курсами" href="/admin/courses"/>;
  if (!user.studentId) throw new Error("No student profile");
  const records = await pageData(myCourses(user.studentId), "/my-courses");
  return <section className="stack"><h1>Мои курсы</h1>
    {!records.length && <Empty title="Вы ещё не записаны на курсы" message="Начните с каталога и выберите интересную тему."/>}
    {records.map(({id, course, progress, enrolledAt}) =>
      <article className="panel my-course" key={id}>
        <Cover id={course.id}/>
        <div className="stack">
          <div><small>Дата записи · {new Date(enrolledAt).toLocaleDateString("ru-RU")}</small>
            <h2><Link href={courseUrl(course.id)}>{course.title}</Link></h2></div>
          {progress ? <ProgressBar progress={progress}/> : <small>Данные о прогрессе пока недоступны.</small>}
          <div className="row">
            <Link className="btn" href={courseUrl(course.id, progress?.nextLessonId)}>
              {progress?.percent === 100 ? "Повторить" : progress?.nextLessonId ? "Продолжить" : "К курсу"} <ArrowRight size={16}/>
            </Link>
            <EnrollForm path="/my-courses" id={course.id} enrollment={id}/>
          </div>
        </div>
      </article>)}
  </section>;
}
