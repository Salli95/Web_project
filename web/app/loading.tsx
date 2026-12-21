export default function Loading() {
  return <div className="stack" role="status">
    <span className="sr-only">Загрузка…</span><div className="skeleton"/>
    <div className="cards">{[1,2,3].map(n => <div key={n} className="skeleton"/>)}</div>
  </div>;
}
