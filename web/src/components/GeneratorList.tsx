import type { LoadState } from "../useGenerators";

type Props = {
  state: LoadState;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onRetry: () => void;
};

export default function GeneratorList({ state, selectedId, onSelect, onRetry }: Props) {
  return (
    <aside className="panel panel--left" aria-labelledby="generators-title">
      <h2 id="generators-title" className="panel__title">
        Generators
      </h2>

      {state.status === "loading" && (
        <p className="empty__body" role="status">
          Loading generators…
        </p>
      )}

      {state.status === "error" && (
        <div className="empty" role="alert">
          <p className="empty__lead">Can't reach the API</p>
          <p className="empty__body">
            Start it with <code>make api-dev</code>, then try again.
          </p>
          <button type="button" className="btn btn--ghost btn--inline" onClick={onRetry}>
            Try again
          </button>
        </div>
      )}

      {state.status === "ready" && state.generators.length === 0 && (
        <div className="empty">
          <p className="empty__lead">No generators yet</p>
          <p className="empty__body">
            Generators added to the <code>generators/</code> folder will be listed here.
          </p>
        </div>
      )}

      {state.status === "ready" && state.generators.length > 0 && (
        <ul className="gen-list">
          {state.generators.map((g) => (
            <li key={g.id}>
              <button
                type="button"
                className="gen-item"
                aria-pressed={g.id === selectedId}
                onClick={() => onSelect(g.id)}
              >
                <span className="gen-item__name">{g.name}</span>
                <span className="gen-item__version">v{g.version}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
