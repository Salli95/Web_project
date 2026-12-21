import Link from "next/link";
import { HeroArt } from "@/components/Artwork";

export default function About() {
  return <section className="hero">
    <div><h1>О Курсоре</h1><p>Здесь собраны видеокурсы по IT. Откройте программу, посмотрите вводный урок и запишитесь, чтобы сохранять прогресс.</p>
      <Link className="btn" href="/courses">Выбрать курс</Link></div><HeroArt/>
  </section>;
}
