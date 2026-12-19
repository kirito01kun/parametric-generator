import { useState } from "react";
import Header from "./components/Header";
import GeneratorList from "./components/GeneratorList";
import Viewport from "./components/Viewport";
import ParameterPanel from "./components/ParameterPanel";
import { useTheme } from "./useTheme";
import { useGenerators } from "./useGenerators";
import { useParameters } from "./useParameters";

export default function App() {
  const [theme, toggleTheme] = useTheme();
  const [loadState, reload] = useGenerators();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const selected =
    loadState.status === "ready"
      ? loadState.generators.find((g) => g.id === selectedId) ?? null
      : null;

  const params = useParameters(selected?.id ?? null);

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
        <Viewport generator={selected} />
        <ParameterPanel generator={selected} params={params} />
      </main>
    </div>
  );
}
