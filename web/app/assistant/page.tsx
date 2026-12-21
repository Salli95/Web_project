import { verifySession } from "@/lib/dal";
import { Advisor } from "@/components/Advisor";

export const metadata = { title: "AI-помощник" };
export default async function Assistant() {
  await verifySession("/assistant");
  return <section className="stack">
    <h1>AI-помощник</h1>
    <p>Опишите цель, задайте вопрос или найдите курс, даже если не помните его название.</p>
    <div className="cards advisors"><Advisor mode="recommend"/><Advisor mode="ask"/><Advisor mode="search"/></div>
  </section>;
}
