import { useState } from "react";
import type { GeneratorInfo } from "../api";
import type { Parameters } from "../useParameters";
import type { ChecksState } from "../useChecks";
import type { Exporter } from "../useExport";
import type { Designs } from "../useDesigns";
import type { PresetsState } from "../usePresets";
import ChecksPanel from "./ChecksPanel";
import { isVisible, type PartsField, type Points } from "../schema";
import ParameterField from "./ParameterField";
import DesignsPanel from "./DesignsPanel";
import PresetPicker from "./PresetPicker";

function Settings({ generator, params }: { generator: GeneratorInfo | null; params: Parameters }) {
  const { state, values, setValue, reset, undo, redo, canUndo, canRedo, atDefaults, retry } = params;
  // Which part of the curve is selected (shared by the curve editor's bands and the part settings)
  const [part, setPart] = useState(0);
  return (
    <section className="section" aria-labelledby="section-settings">
      <div className="section__head">
        <h3 id="section-settings" className="section__title">
          Settings
        </h3>
        {state.status === "ready" && (
          <div className="section__actions">
            <button type="button" className="btn btn--ghost btn--inline" onClick={undo} disabled={!canUndo} title="Undo (Ctrl+Z)">
              Undo
            </button>
            <button type="button" className="btn btn--ghost btn--inline" onClick={redo} disabled={!canRedo} title="Redo (Ctrl+Shift+Z)">
              Redo
            </button>
            <button type="button" className="btn btn--ghost btn--inline" onClick={reset} disabled={atDefaults}>
              Reset
            </button>
          </div>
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
          {(() => {
            const visible = state.fields.filter((f) => isVisible(f, values));
            // part settings are on screen: the curve whose stretches they belong to shows them as bands
            const partsField = visible.find((f): f is PartsField => f.kind === "parts");
            const partCount = partsField && Array.isArray(values[partsField.key]) ? (values[partsField.key] as unknown[]).length : 1;
            const selected = Math.min(part, partCount - 1);
            return visible.map((f) => {
              const curveOf = f.kind === "parts" ? state.fields.find((c) => c.key === f.curveKey) : f;
              const scaleKey = curveOf?.kind === "curve" ? curveOf.scaleKey : null;
              const scaleValue = scaleKey ? values[scaleKey] : undefined;
              const linked = partsField && (f.kind === "parts" || (f.kind === "curve" && f.key === partsField.curveKey));
              const points = partsField?.curveKey ? values[partsField.curveKey] : undefined;
              return (
                <ParameterField
                  key={`${generator.id}-${f.key}`}
                  field={f}
                  value={values[f.key]}
                  generatorId={generator.id}
                  scale={typeof scaleValue === "number" ? scaleValue : undefined}
                  link={linked ? { selected, onSelect: setPart, points: Array.isArray(points) ? (points as Points) : undefined } : undefined}
                  onChange={(v) => setValue(f.key, v)}
                />
              );
            });
          })()}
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
