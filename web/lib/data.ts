import "server-only";
import { cache } from "react";
import { allPages, api, ApiError, request } from "./api";
import { currentUser, pageData, verifySession } from "./dal";
import { courseUrl, validSlug, levels, type Course, type Lesson, type Progress, type Enrollment, type MyCourse } from "./courses";
import { notFound } from "next/navigation";

export type Params = Record<string, string | string[] | undefined>;
export function filters(input: Params) {
  const result = new URLSearchParams();
  for (const [key, options] of Object.entries({
    level: Object.keys(levels), sort: ["popular", "title"], is_elective: ["true", "false"],
    page_size: ["6", "12", "24", "48", "100"],
  })) {
    const value = input[key];
    if (typeof value === "string" && options.includes(value)) result.set(key, value);
  }
  if (typeof input.q === "string" && input.q.trim()) result.set("q", input.q.trim().slice(0,120));
  if (!result.has("page_size")) result.set("page_size", "6");
  result.set("page", String(Math.min(100000, Math.max(1, parseInt(String(input.page), 10) || 1))));
  return result;
}

export async function catalog(params: URLSearchParams) {
  const res = await request("/courses?" + params, {}, false);
  const courses: Course[] = await res.json();
  const total = res.headers.get("x-total-count");
  return { courses, total: total === null ? null : Number(total) };
}

export const getCourse = cache(async (id: string) => {
  if (!validSlug(id)) notFound();
  const course = await pageData(api<Course>(courseUrl(id), {}, false), courseUrl(id));
  if (course.enrolledCount == null) {
    const stats = await allPages<{ courseId: string; enrolled: number }>("/stats/courses", false);
    course.enrolledCount = stats.find(x => x.courseId === id)?.enrolled ?? 0;
  }
  return course;
});

export async function favorites() {
  const user = await currentUser();
  if (user?.role !== "student") return [];
  return allPages<Course>("/favorites");
}

// During the team rollout, an absent optional endpoint must not hide the course.
export async function optional<T>(promise: Promise<T>, fallback: T) {
  try { return await promise; }
  catch (e) {
    if (e instanceof ApiError && [404, 405, 501, 502, 503].includes(e.status)) return fallback;
    throw e;
  }
}

export async function classroom(id: string, lesson?: number) {
  if (!validSlug(id)) notFound();
  const next = courseUrl(id, lesson);
  const user = lesson ? await verifySession(next) : await currentUser();
  const student = user?.role === "student" && user.studentId;
  const [course, lessons, records] = await pageData(Promise.all([
    getCourse(id),
    optional(allPages<Lesson>(courseUrl(id) + "/lessons", !!user), []),
    student ? allPages<Enrollment>("/students/" + student + "/enrollments") : [],
  ]), next);
  const enrollment = records.find(e => e.courseId === id);
  const progress = enrollment ? await pageData(optional(api<Progress>(courseUrl(id) + "/progress"), null), next) : null;
  return { user, course, enrollment, progress, lessons: lessons.filter(l => l.hasVideo !== false) };
}

export async function myCourses(studentId: number) {
  const query = `query MyCourses($id: ID!) {
    student(id: $id) {
      enrollments {
        id enrolledAt
        course { id title description credits isElective likes level lessonsCount durationSeconds }
        progress { completedLessons totalLessons percent nextLessonId }
      }
    }
  }`;
  type Result = {
    data?: { student: { enrollments: MyCourse[] } | null };
    errors?: { message: string }[];
  };
  const result = await api<Result>("/graphql", {
    method: "POST", body: JSON.stringify({ query, variables: { id: String(studentId) } }),
  });
  // The initial lab schema has no lesson fields yet. Keep existing records
  // accessible during rollout, but never substitute data for an access denial.
  if (result.errors?.some(e => /Cannot query field "(progress|lessonsCount|durationSeconds)"/.test(e.message))) {
    type Legacy = Enrollment & { courseTitle: string; enrolledAt: string };
    const records = await allPages<Legacy>("/students/" + studentId + "/enrollments");
    return records.map(row => ({
      ...row, course: { id: row.courseId, title: row.courseTitle }, progress: null,
    }));
  }
  if (result.errors?.length || !result.data?.student) throw new ApiError(502);
  return result.data.student.enrollments;
}
