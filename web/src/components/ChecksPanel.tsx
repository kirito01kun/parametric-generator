import { describeCheckOptions, estimateRows, measurementRows, statusOf } from "../report";
import type { ChecksState } from "../useChecks";

type Props = { state: ChecksState; hasGenerator: boolean };

const TAG = { error: "Error", warning: "Warning" } as const;

export default function ChecksPanel({ state, hasGenerator }: Props) {
  const { report } = state;
  const stale = state.status === "loading" || state.status === "error";

  return (
    <section className="section" aria-labelledby="section-checks">
      <div className="section__head">
        <h3 id="section-checks" className="section__title">
          Checks
        </h3>
        {state.status === "loading" && report && (
          <span className="checks__busy" role="status">
            Checking…
          </span>
        )}
      </div>

      {(!hasGenerator || state.status === "idle") && (
        <div className="empty">
          <p className="empty__lead">Not checked yet</p>
          <p className="empty__body">Print checks run on each model: wall thickness, overhangs and size.</p>
        </div>
      )}

      {hasGenerator && state.status === "loading" && !report && (
        <p className="empty__body" role="status">
          Checking the model…
        </p>
      )}

      {hasGenerator && state.status === "error" && (
        <p className="checks__error" role="alert">
          {state.message}
          {report ? " Showing the last result." : ""}
        </p>
      )}

      {hasGenerator && report && (
        <div className={stale ? "checks checks--stale" : "checks"}>
          <p className={`checks__status checks__status--${statusOf(report)}`}>{report.summary}</p>

          {report.issues.length > 0 && (
            <ul className="checks__issues">
              {report.issues.map((issue, i) => (
                <li key={`${issue.code}-${i}`} className={`issue issue--${issue.severity}`}>
                  <span className="issue__tag">{TAG[issue.severity]}</span> {issue.message}
                </li>
              ))}
            </ul>
          )}

          <dl className="checks__facts">
            {measurementRows(report.measurements).map((row) => (
              <div key={row.label} className="checks__fact">
                <dt>{row.label}</dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>
          {(() => {
            const est = estimateRows(report.estimate);
            return est ? (
              <>
                <h4 className="checks__subtitle">Print estimate</h4>
                <dl className="checks__facts">
                  {est.rows.map((row) => (
                    <div key={row.label} className="checks__fact">
                      <dt>{row.label}</dt>
                      <dd>{row.value}</dd>
                    </div>
                  ))}
                </dl>
                <p className="checks__note">
                  Rough estimate for {est.basis}. Your slicer will differ, and supports and brims are not counted.
                </p>
              </>
            ) : null;
          })()}
          {report.advice && report.advice.length > 0 && (
            <>
              <h4 className="checks__subtitle">Print advice</h4>
              <ul className="advice">
                {report.advice.map((item) => (
                  <li key={item.code} className={`advice__item advice__item--${item.code}`}>
                    <strong className="advice__title">{item.title}</strong>
                    <span className="advice__message">{item.message}</span>
                  </li>
                ))}
              </ul>
              <p className="checks__note">Advice from the shape alone. It never blocks an export.</p>
            </>
          )}
          {describeCheckOptions(report.check_options).length > 0 && (
            <p className="checks__note">
              This design is checked with its own limits: {describeCheckOptions(report.check_options).join(", ")}.
            </p>
          )}
          <p className="checks__note">Quick check. The full check runs again when you export.</p>
        </div>
      )}
    </section>
  );
}
