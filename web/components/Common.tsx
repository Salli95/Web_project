import Link from "next/link";
import type { Progress } from "@/lib/courses";
import { ArrowLeft, ArrowRight } from "lucide-react";

export function Empty({ title, message, href = "/courses", label = "В каталог" }: {
  title: string; message: string; href?: string; label?: string;
}) {
  return <section className="empty"><h2>{title}</h2><p>{message}</p>
    <Link className="btn" href={href}>{label}<ArrowRight size={17}/></Link></section>;
}

export function Denied() {
  return <Empty title="Недостаточно прав" message="Эта страница доступна только администраторам." />;
}

export function Back({ href = "/courses", children = "К каталогу" }: { href?: string; children?: React.ReactNode }) {
  return <Link className="back" href={href}><ArrowLeft size={16}/>{children}</Link>;
}

export function ProgressBar({ progress }: { progress: Progress }) {
  return <div className="progress">
    <div className="spread"><span>Пройдено {progress.completedLessons} из {progress.totalLessons}</span><strong>{progress.percent}%</strong></div>
    <progress value={progress.percent} max={100} aria-label="Прогресс курса"/>
  </div>;
}
