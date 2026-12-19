import { lazy, Suspense, useState } from "react";
import type { GeneratorInfo } from "../api";
import { sizeOf } from "../mesh";
import type { PreviewState } from "../usePreview";
import ViewportBoundary from "./ViewportBoundary";

// three.js is large: load it only when there is something to draw.
const ModelScene = lazy(() => import("./ModelScene"));

type Props = { generator: GeneratorInfo | null; preview: PreviewState };

function Placeholder({ lead, body, alert = false }: { lead: string; body: string; alert?: boolean }) {
  return (
    <>
      <div className="viewport__grid" aria-hidden="true" />
      <div className="viewport__empty" role={alert ? "alert" : "status"}>
        <svg
          className="viewport__drawing"
          viewBox="0 0 220 280"
          role="img"
          aria-label="Outline of a vase with dimension lines"
        >
          {/* centre line */}
          <line x1="110" y1="14" x2="110" y2="268" className="dr-centre" />
          {/* vase profile, both sides */}
          <path
            className="dr-profile"
            d="M88 30 C 88 62, 70 80, 66 126 C 62 172, 82 196, 82 230 L 82 250 L 138 250 L 138 230 C 138 196, 158 172, 154 126 C 150 80, 132 62, 132 30 Z"
          />
          {/* height dimension */}
          <line x1="186" y1="30" x2="186" y2="250" className="dr-dim" />
          <line x1="178" y1="30" x2="194" y2="30" className="dr-dim" />
          <line x1="178" y1="250" x2="194" y2="250" className="dr-dim" />
          {/* base width dimension */}
          <line x1="82" y1="266" x2="138" y2="266" className="dr-dim" />
          <line x1="82" y1="258" x2="82" y2="274" className="dr-dim" />
          <line x1="138" y1="258" x2="138" y2="274" className="dr-dim" />
        </svg>
        <p className="empty__lead">{lead}</p>
        <p className="empty__body">{body}</p>
      </div>
    </>
  );
}

const mm = (n: number) => n.toFixed(1);

export default function Viewport({ generator, preview }: Props) {
  const [resetKey, setResetKey] = useState(0);
  const { mesh } = preview;

  let content;
  if (!generator) {
    content = <Placeholder lead="Nothing to preview" body="Pick a generator to see its shape here." />;
  } else if (!mesh && preview.status === "error") {
    content = <Placeholder lead="Can't build this shape" body={preview.message} alert />;
  } else if (!mesh) {
    content = <Placeholder lead={generator.name} body="Building the preview…" />;
  } else {
    const [w, d, h] = sizeOf(mesh);
    content = (
      <ViewportBoundary>
        <div className="viewport__stage">
          <Suspense fallback={<p className="viewport__note">Loading the 3D view…</p>}>
            <ModelScene mesh={mesh} resetKey={resetKey} />
          </Suspense>
        </div>
        <p className="viewport__size">
          <span className="viewport__size-label">Model</span> {mm(w)} × {mm(d)} × {mm(h)} mm
          <span className="viewport__size-bed">
            Print box {mesh.bed[0]} × {mesh.bed[1]} × {mesh.bed[2]} mm
          </span>
        </p>
        <button type="button" className="btn btn--ghost btn--inline viewport__reset" onClick={() => setResetKey((n) => n + 1)}>
          Reset view
        </button>
        {preview.status === "loading" && (
          <p className="viewport__badge" role="status">
            Updating…
          </p>
        )}
        {preview.status === "error" && (
          <p className="viewport__badge viewport__badge--error" role="alert">
            {preview.message} Showing the last shape that worked.
          </p>
        )}
      </ViewportBoundary>
    );
  }

  return (
    <section className="viewport" aria-label="3D preview">
      {content}
    </section>
  );
}
