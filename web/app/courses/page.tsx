import { HeroArt } from "@/components/Artwork";
import { CatalogControls } from "@/components/ElectiveFilter";
import { Cards } from "@/components/CourseCard";
import { Empty } from "@/components/Common";
import { currentUser, pageData } from "@/lib/dal";
import { catalog, favorites, filters, optional, type Params } from "@/lib/data";

export default async function Courses({ searchParams }: { searchParams: Promise<Params> }) {
  const params = filters(await searchParams);
  const [{ courses, total }, user, saved] = await pageData(Promise.all([
    catalog(params), currentUser(), optional(favorites(), []),
  ]), "/courses?" + params);
  return <CatalogControls query={params.toString()} total={total} size={courses.length} artwork={<HeroArt/>}>
    {courses.length ? <Cards courses={courses} favorites={saved} role={user?.role}/> :
      <Empty title="Курсы не найдены" message="Попробуйте другое название или измените фильтры." label="Все курсы"/>}
  </CatalogControls>;
}
