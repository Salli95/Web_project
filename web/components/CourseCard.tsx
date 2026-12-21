import { ArrowUpRight, Clock3, Heart, PlaySquare, GraduationCap } from "lucide-react";
import Link from "next/link";
import { levels, duration, courseUrl, count, type Course } from "@/lib/courses";
import { Favorite } from "./Favorite";
import { Cover } from "./Artwork";
import { Card } from "./ui/card";
import type { CurrentUser } from "@/lib/dal";

export function CourseCard({ course, saved, role }: { course: Course; saved: boolean; role?: CurrentUser["role"] }) {
  return <Card className="course-card">
    <div className="card-art">
      <Cover id={course.id}/>
      <span className="badge">{levels[course.level]}</span>
      {role !== "admin" && <div className="save"><Favorite id={course.id} saved={saved} guest={!role}/></div>}
    </div>
    <div className="card-body">
      <div className="spread"><span className="meta">{course.isElective ? "Факультатив" : "Обязательный"}</span>
        <span className="row likes"><Heart size={16}/>{course.likes}</span></div>
      <h2><Link href={courseUrl(course.id)}>{course.title}</Link></h2>
      <p>{course.description}</p>
      <div className="metrics">
        <span><PlaySquare/>{count(course.lessonsCount ?? 0, "урок", "урока", "уроков")}</span>
        <span><Clock3/>{duration(course.durationSeconds)}</span>
        <span><GraduationCap/>{count(course.credits,"кредит","кредита","кредитов")}</span>
        <ArrowUpRight className="jump" aria-hidden/>
      </div>
    </div>
  </Card>;
}

export function Cards({ courses, favorites = [], role }: { courses: Course[]; favorites?: Course[]; role?: CurrentUser["role"] }) {
  const ids = new Set(favorites.map(f => f.id));
  return <div className="cards">{courses.map(course =>
    <CourseCard key={course.id} course={course} role={role} saved={ids.has(course.id)}/>)}</div>;
}
