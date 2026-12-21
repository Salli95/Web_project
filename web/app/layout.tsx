import type { Metadata } from "next";
import Link from "next/link";
import { Navigation } from "@/components/Navigation";
import { currentUser } from "@/lib/dal";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Курсор — каталог курсов", template: "%s · Курсор" },
  description: "Видеокурсы по программированию, базам данных и веб-технологиям.",
  icons: { icon: "/cursor.svg" },
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // The shell and the error boundary must still render during an API outage.
  const user = await currentUser().catch(() => null);
  return <html lang="ru"><body>
    <a href="#content" className="skip">К содержанию</a>
    <Navigation role={user?.role}/>
    <main className="wrap" id="content">{children}</main>
    <footer><div className="wrap"><span>Курсор</span><Link href="/about">О проекте</Link></div></footer>
  </body></html>;
}
