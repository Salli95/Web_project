export const levels = {
  beginner: "Начальный",
  intermediate: "Средний",
  advanced: "Продвинутый",
};

export type Course = {
  id: string;
  title: string;
  description: string;
  level: keyof typeof levels;
  credits: number;
  isElective: boolean;
  likes: number;
  lessonsCount?: number;
  durationSeconds?: number;
  enrolledCount?: number;
};

export type Lesson = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
  description?: string;
  hasVideo?: boolean;
  videoType?: string;
  videoSize?: number;
  courseId?: string;
};

export type Progress = {
  completedLessonIds?: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  nextLessonId: number | null;
};

export type Enrollment = { id: number | string; courseId: string };
export type MyCourse = Enrollment & { enrolledAt: string; course: Course; progress: Progress };
export type Comment = {
  id: number;
  studentId: number;
  studentName?: string;
  authorName?: string;
  text: string;
  createdAt: string;
};

export type Feedback = { error?: string; fields?: Record<string, string>; ok?: boolean };
export const slug = /^[a-z0-9]+(-[a-z0-9]+)*$/;
export function validSlug(id: unknown): id is string {
  return typeof id === "string" && id.length <= 64 && slug.test(id);
}

export function duration(seconds = 0) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  return [h && h + " ч", m && m + " мин", !h && s && s + " сек"].filter(Boolean).join(" ") || "0 мин";
}

export function count(n: number, one: string, few: string, many: string) {
  const form = new Intl.PluralRules("ru").select(n);
  return n + " " + (form === "one" ? one : form === "few" ? few : many);
}

export function loginUrl(next: string, expired = false) {
  return "/login?next=" + encodeURIComponent(next) + (expired ? "&expired=1" : "");
}

export function courseUrl(id: string, lessonId?: number | null) {
  return "/courses/" + encodeURIComponent(id) + (lessonId ? "/lessons/" + lessonId : "");
}

export function safePath(raw: unknown) {
  const fallback = "/my-courses";
  if (typeof raw !== "string" || !raw.startsWith("/") || raw.length > 2048) return fallback;
  try {
    const decoded = decodeURIComponent(raw);
    if (decoded.startsWith("//") || decoded.includes("\\") || /[\r\n\t]/.test(decoded)) return fallback;
    const url = new URL(raw, "https://local.invalid");
    if (url.origin !== "https://local.invalid" || url.pathname.startsWith("//")) return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}
