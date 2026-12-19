import type { GeneratorInfo } from "../api";

type Props = { generator: GeneratorInfo | null };

export default function Viewport({ generator }: Props) {
  return (
    <section className="viewport" aria-label="3D preview">
      <div className="viewport__grid" aria-hidden="true" />
      <div className="viewport__empty">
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
        {generator ? (
          <>
            <p className="empty__lead">{generator.name}</p>
            <p className="empty__body">The 3D preview is not built yet. It comes in a later step.</p>
          </>
        ) : (
          <>
            <p className="empty__lead">Nothing to preview</p>
            <p className="empty__body">Pick a generator to see its shape here.</p>
          </>
        )}
      </div>
    </section>
  );
}
