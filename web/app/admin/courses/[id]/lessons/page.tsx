import { notFound } from "next/navigation";
import { allPages } from "@/lib/api";
import { pageData, verifySession } from "@/lib/dal";
import { getCourse } from "@/lib/data";
import { type Lesson, courseUrl, validSlug } from "@/lib/courses";
import { Denied, Back } from "@/components/Common";
import { LessonTable } from "@/components/Admin";

export default async function AdminLessons({ params }: { params: Promise<{id:string}> }) {
  const { id } = await params;
  if (!validSlug(id)) notFound();
  const path = courseUrl(id) + "/lessons";
  const user = await verifySession("/admin" + path);
  if (user.role !== "admin") return <Denied/>;
  const [course, lessons] = await pageData(Promise.all([getCourse(id), allPages<Lesson>(path)]), "/admin" + path);
  return <div className="stack">
    <Back href="/admin/courses">Управление курсами</Back>
    <LessonTable course={course} lessons={lessons} limit={Number(process.env.MAX_VIDEO_MB) || 50}/>
  </div>;
}
