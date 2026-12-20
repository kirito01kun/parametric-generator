import { useState } from "react";
import { presetImageUrl } from "../api";
import { activePreset, presetLabel, presetValues } from "../presets";
import type { Field, Values } from "../schema";
import type { PresetsState } from "../usePresets";

type Props = {
  generatorId: string | null;
  state: PresetsState;
  /** The form's fields, or null while they load: a preset cannot be applied before that. */
  fields: Field[] | null;
  values: Values;
  onApply: (values: Values) => void;
  onRetry: () => void;
};

/** A picture of the preset, or a plain card when there is none yet (run `python cli/main.py gallery <id>`). */
function Picture({ generatorId, name }: { generatorId: string; name: string }) {
  const [missing, setMissing] = useState(false);
  if (missing) return <span className="preset__picture preset__picture--none" aria-hidden="true" />;
  return (
    <img
      className="preset__picture"
      src={presetImageUrl(generatorId, name)}
      alt=""
      loading="lazy"
      width={160}
      height={200}
      onError={() => setMissing(true)}
    />
  );
}

export default function PresetPicker({ generatorId, state, fields, values, onApply, onRetry }: Props) {
  return (
    <section className="section" aria-labelledby="section-presets">
      <h3 id="section-presets" className="section__title">
        Presets
      </h3>

      {(generatorId === null || state.status === "idle") && (
        <div className="empty">
          <p className="empty__lead">No presets to show</p>
          <p className="empty__body">Ready-made settings appear when you pick a generator.</p>
        </div>
      )}

      {generatorId !== null && state.status === "loading" && (
        <p className="empty__body" role="status">
          Loading presets…
        </p>
      )}

      {generatorId !== null && state.status === "error" && (
        <div className="empty" role="alert">
          <p className="empty__lead">Can't load the presets</p>
          <p className="empty__body">The API did not send them. Check that it is running.</p>
          <button type="button" className="btn btn--ghost btn--inline" onClick={onRetry}>
            Try again
          </button>
        </div>
      )}

      {generatorId !== null && state.status === "ready" && Object.keys(state.presets).length === 0 && (
        <div className="empty">
          <p className="empty__lead">No presets yet</p>
          <p className="empty__body">Saved parameter sets for this generator are listed here.</p>
        </div>
      )}

      {generatorId !== null && state.status === "ready" && Object.keys(state.presets).length > 0 && (
        <PresetList generatorId={generatorId} presets={state.presets} fields={fields} values={values} onApply={onApply} />
      )}
    </section>
  );
}

function PresetList({
  generatorId, presets, fields, values, onApply,
}: { generatorId: string; presets: Record<string, Values>; fields: Field[] | null; values: Values; onApply: (values: Values) => void }) {
  const active = fields ? activePreset(fields, presets, values) : null;
  return (
    <>
      <ul className="presets">
        {Object.entries(presets).map(([name, preset]) => (
          <li key={name}>
            <button
              type="button"
              className={`preset${active === name ? " preset--active" : ""}`}
              aria-pressed={active === name}
              disabled={fields === null}
              onClick={() => fields && onApply(presetValues(fields, preset))}
            >
              <Picture generatorId={generatorId} name={name} />
              <span className="preset__name">{presetLabel(name)}</span>
            </button>
          </li>
        ))}
      </ul>
      {fields && (
        <p className="presets__status" role="status">
          {active ? `Showing the ${presetLabel(active)} preset.` : "Custom settings: no preset matches."}
        </p>
      )}
    </>
  );
}
