import type { GeneratorInfo } from "../api";
import type { Parameters } from "../useParameters";
import ParameterField from "./ParameterField";

type SectionProps = { title: string; lead: string; body: string };

function Section({ title, lead, body }: SectionProps) {
  const id = `section-${title.toLowerCase()}`;
  return (
    <section className="section" aria-labelledby={id}>
      <h3 id={id} className="section__title">
        {title}
      </h3>
      <div className="empty">
        <p className="empty__lead">{lead}</p>
        <p className="empty__body">{body}</p>
      </div>
    </section>
  );
}

function Settings({ generator, params }: { generator: GeneratorInfo | null; params: Parameters }) {
  const { state, values, setValue, reset, atDefaults, retry } = params;
  return (
    <section className="section" aria-labelledby="section-settings">
      <div className="section__head">
        <h3 id="section-settings" className="section__title">
          Settings
        </h3>
        {state.status === "ready" && (
          <button type="button" className="btn btn--ghost btn--inline" onClick={reset} disabled={atDefaults}>
            Reset
          </button>
        )}
      </div>

      {(!generator || state.status === "idle") && (
        <div className="empty">
          <p className="empty__lead">No settings to show</p>
          <p className="empty__body">Sliders and inputs appear when you pick a generator.</p>
        </div>
      )}

      {generator && state.status === "loading" && (
        <p className="empty__body" role="status">
          Loading settings…
        </p>
      )}

      {generator && state.status === "error" && (
        <div className="empty" role="alert">
          <p className="empty__lead">Can't load the settings</p>
          <p className="empty__body">The API did not send them. Check that it is running.</p>
          <button type="button" className="btn btn--ghost btn--inline" onClick={retry}>
            Try again
          </button>
        </div>
      )}

      {generator && state.status === "ready" && state.fields.length === 0 && (
        <div className="empty">
          <p className="empty__lead">No settings</p>
          <p className="empty__body">{generator.name} has nothing to adjust.</p>
        </div>
      )}

      {generator && state.status === "ready" && state.fields.length > 0 && (
        <form className="params" onSubmit={(e) => e.preventDefault()}>
          {state.fields.map((f) => (
            <ParameterField key={`${generator.id}-${f.key}`} field={f} value={values[f.key]} onChange={(v) => setValue(f.key, v)} />
          ))}
        </form>
      )}
    </section>
  );
}

type Props = { generator: GeneratorInfo | null; params: Parameters };

export default function ParameterPanel({ generator, params }: Props) {
  return (
    <aside className="panel panel--right" aria-labelledby="parameters-title">
      <h2 id="parameters-title" className="panel__title">
        Parameters
      </h2>
      <Settings generator={generator} params={params} />
      <Section
        title="Presets"
        lead="No presets yet"
        body="Saved parameter sets for a generator are listed here."
      />
      <Section
        title="Checks"
        lead="Not checked yet"
        body="Print checks run on each model: wall thickness, overhangs and size."
      />
      <div className="panel__footer">
        <button type="button" className="btn btn--primary" disabled>
          Export STL
        </button>
      </div>
    </aside>
  );
}
