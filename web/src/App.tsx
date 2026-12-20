import { useState } from "react";
import Header from "./components/Header";
import GeneratorList from "./components/GeneratorList";
import Viewport from "./components/Viewport";
import ParameterPanel from "./components/ParameterPanel";
import { useTheme } from "./useTheme";
import { useGenerators } from "./useGenerators";
import { useParameters } from "./useParameters";
import { usePreview } from "./usePreview";
import { useChecks } from "./useChecks";
import { useExport } from "./useExport";
import { useDesigns } from "./useDesigns";
import { usePresets } from "./usePresets";

export default function App() {
  const [theme, toggleTheme] = useTheme();
  const [loadState, reload] = useGenerators();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const selected =
    loadState.status === "ready"
      ? loadState.generators.find((g) => g.id === selectedId) ?? null
      : null;

  const params = useParameters(selected?.id ?? null);
  const ready = params.state.status === "ready";
  const preview = usePreview(selected?.id ?? null, params.values, ready);
  const checks = useChecks(selected?.id ?? null, params.values, ready);
  const exporter = useExport(selected?.id ?? null, params.values);
  const [presets, retryPresets] = usePresets(selected?.id ?? null);
  const designs = useDesigns(selected?.id ?? null);

  return (
    <div className="app">
      <Header theme={theme} onToggleTheme={toggleTheme} />
      <main className="workspace">
        <GeneratorList
          state={loadState}
          selectedId={selected?.id ?? null}
          onSelect={setSelectedId}
          onRetry={reload}
        />
        <Viewport generator={selected} preview={preview} />
        <ParameterPanel
          generator={selected}
          params={params}
          presets={presets}
          designs={designs}
          onRetryPresets={retryPresets}
          checks={checks}
          exporter={exporter}
        />
      </main>
    </div>
  );
}
