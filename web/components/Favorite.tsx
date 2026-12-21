"use client";

import { Bookmark } from "lucide-react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { setFavorite } from "@/app/courses/actions";
import { loginUrl } from "@/lib/courses";
import { useTask, Alert } from "./Form";

export function Favorite({ id, saved, guest }: { id: string; saved: boolean; guest: boolean }) {
  const path = usePathname();
  const query = useSearchParams().toString();
  const next = path + (query ? "?" + query : "");
  const { pending, result, run } = useTask();
  const label = saved ? "Убрать из избранного" : "В избранное";
  if (guest) return <Link href={loginUrl(next)} aria-label={label} title={label} className="icon-btn"><Bookmark /></Link>;
  return <div className="favorite">
    <button aria-pressed={saved} aria-label={label} title={label} className="icon-btn"
      disabled={pending} onClick={() => run(() => setFavorite(id, !saved, next))}>
      <Bookmark fill={saved ? "currentColor" : "none"} />
    </button>
    <Alert text={result?.error} />
  </div>;
}
