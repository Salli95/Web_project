import { Cards } from "@/components/CourseCard";
import { Empty } from "@/components/Common";
import { verifySession, pageData } from "@/lib/dal";
import { favorites } from "@/lib/data";
import { ApiError } from "@/lib/api";

export const metadata = { title: "Избранное" };
export default async function Favorites() {
  const user = await verifySession("/favorites");
  if (user.role !== "student") return <Empty title="Избранное" message="Сохранять курсы можно в профиле студента."/>;
  const courses = await pageData(favorites().catch(e => {
    if (e instanceof ApiError && e.status === 404) throw new ApiError(503);
    throw e;
  }), "/favorites");
  return <section className="stack"><h1>Избранное</h1>
    {courses.length ? <Cards courses={courses} favorites={courses} role="student"/> :
      <Empty title="Здесь пока пусто" message="Нажмите на закладку на карточке курса, чтобы сохранить его здесь."/>}
  </section>;
}
