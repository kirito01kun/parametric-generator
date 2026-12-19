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

export default function ParameterPanel() {
  return (
    <aside className="panel panel--right" aria-labelledby="parameters-title">
      <h2 id="parameters-title" className="panel__title">
        Parameters
      </h2>
      <Section
        title="Settings"
        lead="No settings to show"
        body="Sliders and inputs appear when you pick a generator."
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
