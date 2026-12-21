import { verifySession } from "@/lib/dal";
import { logout } from "./actions";
import { LogOut, UserRound } from "lucide-react";

export default async function Account() {
  const user = await verifySession("/account");
  return <section className="panel auth stack">
    <UserRound size={32}/><h1>Мой профиль</h1>
    <p>{user.email}</p><p>{user.role === "admin" ? "Администратор" : "Студент"}</p>
    <form action={logout}><button className="btn secondary">Выйти <LogOut size={18}/></button></form>
  </section>;
}
