import { useState } from "react";
import { activeDesign, checkName, MAX_NAME_CHARS, savedDay, type Design } from "../designs";
import { presetValues } from "../presets";
import type { Field, Values } from "../schema";
import type { Designs } from "../useDesigns";

type Props = {
  generatorId: string | null;
  designs: Designs;
  /** The form's fields, or null while they load: a design cannot be applied or saved before that. */
  fields: Field[] | null;
  values: Values;
  onApply: (values: Values) => void;
};

export default function DesignsPanel({ generatorId, designs, fields, values, onApply }: Props) {
  const { state } = designs;
  return (
    <section className="section" aria-labelledby="section-designs">
      <h3 id="section-designs" className="section__title">
        My designs
      </h3>

      {(generatorId === null || state.status === "idle") && (
        <div className="empty">
          <p className="empty__lead">No designs to show</p>
          <p className="empty__body">Your saved designs appear when you pick a generator.</p>
        </div>
      )}

      {generatorId !== null && state.status === "loading" && (
        <p className="empty__body" role="status">
          Loading your designs…
        </p>
      )}

      {generatorId !== null && state.status === "error" && (
        <div className="empty" role="alert">
          <p className="empty__lead">Can't load your designs</p>
          <p className="empty__body">The API did not send them. Check that it is running.</p>
          <button type="button" className="btn btn--ghost btn--inline" onClick={designs.retry}>
            Try again
          </button>
        </div>
      )}

      {generatorId !== null && state.status === "ready" && (
        <>
          <SaveForm designs={designs} canSave={fields !== null} values={values} />
          {state.designs.length === 0 ? (
            <div className="empty">
              <p className="empty__lead">No saved designs yet</p>
              <p className="empty__body">Adjust the settings, name them above and save. They stay here for next time.</p>
            </div>
          ) : (
            <DesignList designs={designs} list={state.designs} fields={fields} values={values} onApply={onApply} />
          )}
        </>
      )}

      {designs.notice && (
        <p className={`designs__notice designs__notice--${designs.notice.kind}`} role={designs.notice.kind === "error" ? "alert" : "status"}>
          {designs.notice.text}
        </p>
      )}
    </section>
  );
}

function SaveForm({ designs, canSave, values }: { designs: Designs; canSave: boolean; values: Values }) {
  const [name, setName] = useState("");
  const checked = checkName(name);
  return (
    <form
      className="designs__save"
      onSubmit={async (e) => {
        e.preventDefault();
        if (checked.ok && canSave && (await designs.save(checked.name, values))) setName("");
      }}
    >
      <label className="designs__label" htmlFor="design-name">
        Save the current settings as
      </label>
      <div className="designs__row">
        <input
          id="design-name"
          className="designs__input"
          type="text"
          value={name}
          maxLength={MAX_NAME_CHARS}
          placeholder="Name of the design"
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" className="btn btn--primary btn--inline" disabled={!checked.ok || !canSave || designs.busy}>
          Save
        </button>
      </div>
    </form>
  );
}

function DesignList({
  designs, list, fields, values, onApply,
}: { designs: Designs; list: Design[]; fields: Field[] | null; values: Values; onApply: (values: Values) => void }) {
  const active = fields ? activeDesign(fields, list, values) : null;
  const [renaming, setRenaming] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  return (
    <>
      <ul className="designs">
        {list.map((d) => (
          <li key={d.id} className={`design${active === d.id ? " design--active" : ""}`}>
            {renaming === d.id ? (
              <form
                className="designs__row"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const c = checkName(draft);
                  if (c.ok && (await designs.rename(d.id, c.name))) setRenaming(null);
                }}
              >
                <input
                  className="designs__input"
                  type="text"
                  aria-label={`New name for ${d.name}`}
                  value={draft}
                  maxLength={MAX_NAME_CHARS}
                  onChange={(e) => setDraft(e.target.value)}
                  autoFocus
                />
                <button type="submit" className="btn btn--primary btn--inline" disabled={!checkName(draft).ok || designs.busy}>
                  Rename
                </button>
                <button type="button" className="btn btn--ghost btn--inline" onClick={() => setRenaming(null)}>
                  Cancel
                </button>
              </form>
            ) : (
              <>
                <button
                  type="button"
                  className="design__apply"
                  aria-pressed={active === d.id}
                  disabled={fields === null}
                  onClick={() => fields && onApply(presetValues(fields, d.values))}
                >
                  <span className="design__name">{d.name}</span>
                  <span className="design__meta">
                    {[savedDay(d.saved), d.outdated ? `saved with an older version (v${d.generator_version})` : ""].filter(Boolean).join(" · ")}
                  </span>
                </button>
                {confirming === d.id ? (
                  <span className="design__actions" role="group" aria-label={`Delete ${d.name}?`}>
                    <span className="design__ask">Delete?</span>
                    <button
                      type="button"
                      className="btn btn--ghost btn--inline"
                      disabled={designs.busy}
                      onClick={async () => {
                        await designs.remove(d.id);
                        setConfirming(null);
                      }}
                    >
                      Yes
                    </button>
                    <button type="button" className="btn btn--ghost btn--inline" onClick={() => setConfirming(null)}>
                      No
                    </button>
                  </span>
                ) : (
                  <span className="design__actions">
                    <button
                      type="button"
                      className="btn btn--ghost btn--inline"
                      title="Replace this design's settings with the current ones"
                      disabled={fields === null || active === d.id || designs.busy}
                      onClick={() => designs.replace(d.id, values)}
                    >
                      Update
                    </button>
                    <button
                      type="button"
                      className="btn btn--ghost btn--inline"
                      onClick={() => {
                        setDraft(d.name);
                        setRenaming(d.id);
                      }}
                    >
                      Rename
                    </button>
                    <button type="button" className="btn btn--ghost btn--inline" onClick={() => setConfirming(d.id)}>
                      Delete
                    </button>
                  </span>
                )}
              </>
            )}
          </li>
        ))}
      </ul>
      {fields && (
        <p className="presets__status" role="status">
          {active ? `Showing your design “${list.find((d) => d.id === active)?.name}”.` : "Settings differ from every saved design."}
        </p>
      )}
    </>
  );
}
