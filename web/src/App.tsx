import Header from "./components/Header";
import GeneratorList from "./components/GeneratorList";
import Viewport from "./components/Viewport";
import ParameterPanel from "./components/ParameterPanel";
import { useTheme } from "./useTheme";

export default function App() {
  const [theme, toggleTheme] = useTheme();

  return (
    <div className="app">
      <Header theme={theme} onToggleTheme={toggleTheme} />
      <main className="workspace">
        <GeneratorList />
        <Viewport />
        <ParameterPanel />
      </main>
    </div>
  );
}
