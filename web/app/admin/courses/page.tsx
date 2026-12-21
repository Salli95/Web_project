import Link from "next/link";
import { verifySession } from "@/lib/dal";
import { catalog, filters, type Params } from "@/lib/data";
import { Denied } from "@/components/Common";
import { CourseTable } from "@/components/Admin";

export const metadata = { title: "Управление курсами" };
export default async function Admin({ searchParams }: { searchParams: Promise<Params> }) {
  const user = await verifySession("/admin/courses");
  if (user.role !== "admin") return <Denied/>;
  const params = filters({ page: (await searchParams).page, page_size:"100", sort:"title" });
  const page = Number(params.get("page"));
  const { courses, total } = await catalog(params);
  return <div className="stack">
    <CourseTable courses={courses}/>
    <div className="spread">
      {page > 1 && <Link className="text-link" href={"?page=" + (page-1)}>Назад</Link>}
      {(total === null ? courses.length === 100 : page*100 < total) && <Link className="text-link" href={"?page=" + (page+1)}>Далее</Link>}
    </div>
  </div>;
}
