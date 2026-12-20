import type { GeneratorInfo } from "../api";
import type { Parameters } from "../useParameters";
import type { ChecksState } from "../useChecks";
import type { Exporter } from "../useExport";
import type { Designs } from "../useDesigns";
import type { PresetsState } from "../usePresets";
import ChecksPanel from "./ChecksPanel";
import { isVisible } from "../schema";
import ParameterField from "./ParameterField";
import DesignsPanel from "./DesignsPanel";
import PresetPicker from "./PresetPicker";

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
          {state.fields
            .filter((f) => isVisible(f, values))
            .map((f) => {
              const scaleValue = f.kind === "curve" && f.scaleKey ? values[f.scaleKey] : undefined;
              return (
                <ParameterField
                  key={`${generator.id}-${f.key}`}
                  field={f}
                  value={values[f.key]}
                  scale={typeof scaleValue === "number" ? scaleValue : undefined}
                  onChange={(v) => setValue(f.key, v)}
                />
              );
            })}
        </form>
      )}
    </section>
  );
}

type Props = {
  generator: GeneratorInfo | null;
  params: Parameters;
  presets: PresetsState;
  designs: Designs;
  onRetryPresets: () => void;
  checks: ChecksState;
  exporter: Exporter;
};

export default function ParameterPanel({ generator, params, presets, designs, onRetryPresets, checks, exporter }: Props) {
  const ready = generator !== null && params.state.status === "ready";
  const blockedByErrors = checks.report !== null && !checks.report.ok;
  const { busy } = exporter;
  return (
    <aside className="panel panel--right" aria-labelledby="parameters-title">
      <h2 id="parameters-title" className="panel__title">
        Parameters
      </h2>
      <DesignsPanel
        generatorId={generator?.id ?? null}
        designs={designs}
        fields={params.state.status === "ready" ? params.state.fields : null}
        values={params.values}
        onApply={params.apply}
      />
      <PresetPicker
        generatorId={generator?.id ?? null}
        state={presets}
        fields={params.state.status === "ready" ? params.state.fields : null}
        values={params.values}
        onApply={params.apply}
        onRetry={onRetryPresets}
      />
      <Settings generator={generator} params={params} />
      <ChecksPanel state={checks} hasGenerator={generator !== null} />
      <div className="panel__footer">
        <button
          type="button"
          className="btn btn--primary"
          disabled={!ready || busy !== null || blockedByErrors}
          onClick={() => exporter.run("stl")}
        >
          {busy === "stl" ? "Preparing the STL…" : "Export STL"}
        </button>
        {blockedByErrors && <p className="export__hint">Fix the errors in Checks to export.</p>}
        <button
          type="button"
          className="btn btn--ghost btn--block"
          disabled={!ready || busy !== null}
          onClick={() => exporter.run("collage")}
        >
          {busy === "collage" ? "Drawing the views…" : "Download views (PNG)"}
        </button>
        {exporter.notice && (
          <p
            className={`export__notice export__notice--${exporter.notice.kind}`}
            role={exporter.notice.kind === "error" ? "alert" : "status"}
          >
            {exporter.notice.text}
          </p>
        )}
      </div>
    </aside>
  );
}
