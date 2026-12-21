"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bookmark, LayoutGrid, BookOpen, Sparkles, Settings2, UserRound } from "lucide-react";
import type { CurrentUser } from "@/lib/dal";

export function Navigation({ role }: { role?: CurrentUser["role"] }) {
  const path = usePathname();
  const items = [
    { href: "/courses", icon: LayoutGrid, title: "Каталог" },
    { href: "/my-courses", icon: BookOpen, title: "Мои курсы" },
    ...(role === "admin" ? [{ href: "/admin/courses", icon: Settings2, title: "Управление" }]
      : [{ href: "/favorites", icon: Bookmark, title: "Избранное" }]),
    { href: "/assistant", icon: Sparkles, title: "AI-помощник" },
  ];
  return <header><div className="wrap topbar">
    <Link className="brand" href="/" aria-label="Курсор, главная">
      <svg viewBox="0 0 40 40" width="38" height="38" fill="none" aria-hidden>
        <rect width="40" height="40" rx="12" fill="#3157ee"/>
        <path d="m9 9 23 9-9 4-4 10z" fill="white"/>
        <path d="m21 21 8 8" stroke="white" strokeWidth="4" strokeLinecap="round"/>
      </svg>Курсор
    </Link>
    <nav aria-label="Основная навигация">{items.map(({href,icon: Icon,title}) => {
      const active = path.startsWith(href) || (path === "/" && href === "/courses");
      return <Link href={href} key={href} aria-current={active ? "page" : undefined}>
        <Icon size={17} aria-hidden/>{title}</Link>;
    })}</nav>
    <div className="user-links">{role ? <Link className="btn secondary" href="/account"><UserRound size={17}/>Профиль</Link> :
      <><Link href="/login">Войти</Link><Link href="/register" className="btn">Регистрация</Link></>}
    </div>
  </div></header>;
}
