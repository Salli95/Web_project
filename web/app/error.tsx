"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return <section className="empty" role="alert"><h1>Не удалось загрузить страницу</h1>
    <p>Проверьте подключение или попробуйте чуть позже.</p>
    <button className="btn" onClick={reset}>Повторить</button>
  </section>;
}
