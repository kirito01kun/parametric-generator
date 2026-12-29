import { useId, useMemo, useState } from "react";
import { libraryImageUrl } from "../api";
import { categoryLabel, filterEntries, type Library } from "../library";
import type { LibraryField } from "../schema";
import { useLibrary } from "../useLibrary";

type PickerProps = {
  label: string;
  hint: string;
  library: Library;
  value: string;
  imageUrl: (entryId: string) => string;
  onChange: (entryId: string) => void;
};

/** A grid of pictures with a search box and category buttons. Shows no data of its own, so it can be rendered and tested on its own. */
export function LibraryPicker({ label, hint, library, value, imageUrl, onChange }: PickerProps) {
  const uid = useId();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string | null>(null);
  const shown = useMemo(() => filterEntries(library.entries, query, category), [library.entries, query, category]);
  const selected = library.entries.find((entry) => entry.id === value);

  return (
    <div className="param lib">
      <div className="param__row">
        <label htmlFor={`${uid}-q`} className="param__label">
          {label}
        </label>
        <span className="lib__selected" aria-live="polite">
          {selected ? selected.name : value}
        </span>
      </div>
      <input
        id={`${uid}-q`}
        type="search"
        className="lib__search"
        placeholder={`Search ${library.entries.length} shapes`}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        aria-describedby={`${uid}-h`}
      />
      <div className="lib__cats" role="group" aria-label="Categories">
        <button type="button" className="lib__cat" aria-pressed={category === null} onClick={() => setCategory(null)}>
          All
        </button>
        {library.categories.map((c) => (
          <button key={c} type="button" className="lib__cat" aria-pressed={category === c} onClick={() => setCategory(category === c ? null : c)}>
            {categoryLabel(c)}
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <p className="param__hint" role="status">
          No shape matches “{query}”.
        </p>
      ) : (
        <ul className="lib__grid">
          {shown.map((entry) => (
            <li key={entry.id}>
              <button type="button" className="lib__item" aria-pressed={entry.id === value} title={entry.name} onClick={() => onChange(entry.id)}>
                <img src={imageUrl(entry.id)} alt="" loading="lazy" width={64} height={64} />
                <span className="lib__name">{entry.name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {hint && (
        <p id={`${uid}-h`} className="param__hint">
          {hint}
        </p>
      )}
    </div>
  );
}

type Props = { generatorId: string; field: LibraryField; value: string | undefined; onChange: (value: string) => void };

/** Loads the generator's library and lets the person pick one of its shapes. */
export default function LibraryBrowser({ generatorId, field, value, onChange }: Props) {
  const [state, reload] = useLibrary(generatorId);
  if (state.status === "loading") {
    return (
      <p className="param__hint" role="status">
        Loading the shapes…
      </p>
    );
  }
  if (state.status === "error") {
    return (
      <div className="param">
        <p className="checks__error" role="alert">
          The shapes could not be loaded. Check that the API is running.
        </p>
        <button type="button" className="btn btn--ghost btn--inline" onClick={reload}>
          Try again
        </button>
      </div>
    );
  }
  return (
    <LibraryPicker
      label={field.label}
      hint={field.hint}
      library={state.library}
      value={typeof value === "string" ? value : field.def}
      imageUrl={(id) => libraryImageUrl(generatorId, id)}
      onChange={onChange}
    />
  );
}
