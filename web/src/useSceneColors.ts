import { useEffect, useState } from "react";

export type SceneColors = { model: string; grid: string; edge: string };

// three.js cannot read CSS variables itself, so the viewport copies them from the stylesheet
// (the theme tokens in styles.css) and refreshes them when the theme changes.
function read(): SceneColors {
  const style = getComputedStyle(document.documentElement);
  const token = (name: string) => style.getPropertyValue(name).trim() || "gray";
  return { model: token("--pen"), grid: token("--line"), edge: token("--ink-soft") };
}

export function useSceneColors(): SceneColors {
  const [colors, setColors] = useState(read);
  useEffect(() => {
    setColors(read());
    const watcher = new MutationObserver(() => setColors(read()));
    watcher.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => watcher.disconnect();
  }, []);
  return colors;
}
