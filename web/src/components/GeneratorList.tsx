export default function GeneratorList() {
  return (
    <aside className="panel panel--left" aria-labelledby="generators-title">
      <h2 id="generators-title" className="panel__title">
        Generators
      </h2>
      <div className="empty">
        <p className="empty__lead">No generators yet</p>
        <p className="empty__body">
          Generators added to the <code>generators/</code> folder will be listed here.
        </p>
      </div>
    </aside>
  );
}
