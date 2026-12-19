import type { Theme } from "../useTheme";

type Props = { theme: Theme; onToggleTheme: () => void };

export default function Header({ theme, onToggleTheme }: Props) {
  return (
    <header className="header">
      <h1 className="header__title">Parametric Generator</h1>
      <button
        type="button"
        className="btn btn--ghost"
        onClick={onToggleTheme}
        aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
      >
        {theme === "light" ? "Dark theme" : "Light theme"}
      </button>
    </header>
  );
}
