import { useId, type KeyboardEvent, type ReactNode } from "react";
import { defaultPart } from "../parts";
import { type Field, type PartList, type PartsField, type PartValues, type Points, type Value } from "../schema";

type Props = {
  field: PartsField;
  value: Value | undefined;
  /** The curve's points: part k is the stretch between point k and point k + 1. */
  points: Points | undefined;
  /** What a height of 1 stands for, in mm (labels only). */
  heightMm?: number;
  selected: number;
  onSelect: (index: number) => void;
  onChange: (value: Value) => void;
  /** Draws one setting of the selected part (the form's own field components). */
  renderField: (field: Field, value: Value | undefined, onChange: (value: Value) => void) => ReactNode;
};

const plain = (n: number) => String(Number(n.toFixed(1))); // 25.0 -> "25"

/** The settings of one part at a time, chosen by number (the numbers are also shown on the curve). */
export default function PartsEditor({ field, value, points, heightMm, selected, onSelect, onChange, renderField }: Props) {
  const uid = useId();
  const parts: PartList = Array.isArray(value) ? (value as PartList) : field.def;
  const index = Math.min(selected, parts.length - 1);
  const part = parts[index];

  const range = (i: number): string => {
    if (!points || !points[i] || !points[i + 1]) return "";
    const [from, to] = [points[i][0], points[i + 1][0]];
    return heightMm
      ? `${plain(from * heightMm)} to ${plain(to * heightMm)} mm high`
      : `${plain(from * 100)} to ${plain(to * 100)} % of the height`;
  };

  const setPart = (i: number, next: PartValues) => onChange(parts.map((p, k) => (k === i ? next : p)));

  const onKeyDown = (e: KeyboardEvent) => {
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = (index + step + parts.length) % parts.length;
    onSelect(next);
    document.getElementById(`${uid}-tab-${next}`)?.focus();
  };

  return (
    <div className="param parts">
      <div className="param__row">
        <span className="param__label" id={`${uid}-label`}>
          {field.label}
        </span>
        <span className="curve__actions">
          <button
            type="button"
            className="btn btn--ghost btn--inline"
            onClick={() => onChange(parts.map(() => ({ ...part })))}
            disabled={parts.length < 2}
          >
            Copy to all parts
          </button>
          <button type="button" className="btn btn--ghost btn--inline" onClick={() => setPart(index, defaultPart(field))}>
            Reset part
          </button>
        </span>
      </div>
      <p className="param__hint">{field.hint}</p>

      <div className="parts__tabs" role="tablist" aria-labelledby={`${uid}-label`} onKeyDown={onKeyDown}>
        {parts.map((_, i) => (
          <button
            key={i}
            id={`${uid}-tab-${i}`}
            type="button"
            role="tab"
            className={`parts__tab${i === index ? " parts__tab--selected" : ""}`}
            aria-selected={i === index}
            aria-controls={`${uid}-panel`}
            aria-label={`Part ${i + 1}${range(i) ? `, ${range(i)}` : ""}`}
            tabIndex={i === index ? 0 : -1}
            onClick={() => onSelect(i)}
          >
            {i + 1}
          </button>
        ))}
      </div>

      <div id={`${uid}-panel`} role="tabpanel" aria-labelledby={`${uid}-tab-${index}`} className="parts__panel">
        <p className="parts__range">
          <strong>Part {index + 1} of {parts.length}</strong>
          {range(index) && <span>: {range(index)}</span>}
        </p>
        {field.itemFields.map((f) => (
          <div key={`${index}-${f.key}`}>{renderField(f, part[f.key], (v) => setPart(index, { ...part, [f.key]: v as PartValues[string] }))}</div>
        ))}
      </div>
    </div>
  );
}
