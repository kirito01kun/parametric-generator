import type { GeneratorInfo } from "../api";

type SectionProps = { title: string; lead: string; body: string };

function Section({ title, lead, body }: SectionProps) {
  const id = `section-${title.toLowerCase()}`;
  return (
    <section className="section" aria-labelledby={id}>
      <h3 id={id} className="section__title">
        {title}
      </h3>
      <div className="empty">
        <p className="empty__lead">{lead}</p>
        <p className="empty__body">{body}</p>
      </div>
    </section>
  );
}

type Props = { generator: GeneratorInfo | null };

export default function ParameterPanel({ generator }: Props) {
  return (
    <aside className="panel panel--right" aria-labelledby="parameters-title">
      <h2 id="parameters-title" className="panel__title">
        Parameters
      </h2>
      <Section
        title="Settings"
        lead={generator ? `${generator.name} selected` : "No settings to show"}
        body={
          generator
            ? "Sliders for its settings are not built yet. They come in the next step."
            : "Sliders and inputs appear when you pick a generator."
        }
      />
      <Section
        title="Presets"
        lead="No presets yet"
        body="Saved parameter sets for a generator are listed here."
      />
      <Section
        title="Checks"
        lead="Not checked yet"
        body="Print checks run on each model: wall thickness, overhangs and size."
      />
      <div className="panel__footer">
        <button type="button" className="btn btn--primary" disabled>
          Export STL
        </button>
      </div>
    </aside>
  );
}
