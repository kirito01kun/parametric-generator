import { useEffect, useId, useState } from "react";
import CurveEditor from "./CurveEditor";
import LibraryBrowser from "./LibraryBrowser";
import PartsEditor from "./PartsEditor";
import {
  clampNumber, formatNumber, isInRange, parseNumber,
  type ChoiceField, type Field, type NumberField, type Points, type ToggleField, type Value,
} from "../schema";

type FieldProps<F extends Field> = { field: F; value: Value | undefined; onChange: (value: Value) => void };

function Hint({ id, text }: { id: string; text: string }) {
  return text ? (
    <p id={id} className="param__hint">
      {text}
    </p>
  ) : null;
}

function NumberInput({ field, value, onChange }: FieldProps<NumberField>) {
  const uid = useId();
  const current = typeof value === "number" ? value : field.def;
  const [draft, setDraft] = useState(formatNumber(current, field.step));
  const typed = parseNumber(draft);
  const outOfRange = typed !== null && !isInRange(typed, field);

  // keep the box in step when the slider or "Reset" changes the value
  useEffect(() => setDraft(formatNumber(current, field.step)), [current, field.step]);

  const commit = () => {
    const n = parseNumber(draft);
    const next = n === null ? current : clampNumber(n, field);
    onChange(next);
    setDraft(formatNumber(next, field.step));
  };

  const range =
    field.min !== null && field.max !== null ? `${field.min} to ${field.max}${field.unit ? " " + field.unit : ""}` : "";

  return (
    <div className="param">
      <div className="param__row">
        <label htmlFor={`${uid}-n`} className="param__label">
          {field.label}
        </label>
        <span className="param__box">
          <input
            id={`${uid}-n`}
            className="param__number"
            type="text"
            inputMode="decimal"
            value={draft}
            aria-invalid={outOfRange}
            aria-describedby={`${uid}-h ${uid}-e`}
            onChange={(e) => {
              setDraft(e.target.value);
              const n = parseNumber(e.target.value);
              if (n !== null && isInRange(n, field)) onChange(field.integer ? Math.round(n) : n);
            }}
            onBlur={commit}
            onKeyDown={(e) => e.key === "Enter" && commit()}
          />
          <span className="param__unit">{field.unit}</span>
        </span>
      </div>
      {field.min !== null && field.max !== null && (
        <input
          className="param__slider"
          type="range"
          min={field.min}
          max={field.max}
          step={field.step}
          value={current}
          aria-label={`${field.label} slider`}
          onChange={(e) => onChange(Number(e.target.value))}
        />
      )}
      <p id={`${uid}-e`} className="param__error" role="status">
        {outOfRange && range ? `Allowed range: ${range}. It will be adjusted.` : ""}
      </p>
      <Hint id={`${uid}-h`} text={field.hint} />
    </div>
  );
}

function ChoiceInput({ field, value, onChange }: FieldProps<ChoiceField>) {
  const uid = useId();
  return (
    <div className="param">
      <div className="param__row">
        <label htmlFor={`${uid}-s`} className="param__label">
          {field.label}
        </label>
        <select
          id={`${uid}-s`}
          className="param__select"
          value={typeof value === "string" ? value : field.def}
          aria-describedby={`${uid}-h`}
          onChange={(e) => onChange(e.target.value)}
        >
          {field.options.map((o) => (
            <option key={o} value={o}>
              {o.charAt(0).toUpperCase() + o.slice(1)}
            </option>
          ))}
        </select>
      </div>
      <Hint id={`${uid}-h`} text={field.hint} />
    </div>
  );
}

function ToggleInput({ field, value, onChange }: FieldProps<ToggleField>) {
  const uid = useId();
  return (
    <div className="param">
      <div className="param__row">
        <label htmlFor={`${uid}-c`} className="param__label">
          {field.label}
        </label>
        <input
          id={`${uid}-c`}
          type="checkbox"
          checked={typeof value === "boolean" ? value : field.def}
          aria-describedby={`${uid}-h`}
          onChange={(e) => onChange(e.target.checked)}
        />
      </div>
      <Hint id={`${uid}-h`} text={field.hint} />
    </div>
  );
}

type Props = {
  field: Field;
  value: Value | undefined;
  /** For the curve editor: what a height of 1 stands for, in mm (the value of the field's scale_key). */
  scale?: number;
  /** Curve and parts: which part is selected, and the curve's points (the parts follow them). */
  link?: { selected: number; onSelect: (index: number) => void; points?: Points };
  /** Library fields load their pictures from this generator. */
  generatorId?: string;
  onChange: (value: Value) => void;
};

export default function ParameterField({ field, value, scale, link, generatorId, onChange }: Props) {
  switch (field.kind) {
    case "number":
      return <NumberInput field={field} value={value} onChange={onChange} />;
    case "choice":
      return <ChoiceInput field={field} value={value} onChange={onChange} />;
    case "library":
      return generatorId ? (
        <LibraryBrowser generatorId={generatorId} field={field} value={typeof value === "string" ? value : undefined} onChange={onChange} />
      ) : (
        <ChoiceInput field={{ ...field, kind: "choice" }} value={value} onChange={onChange} />
      );
    case "toggle":
      return <ToggleInput field={field} value={value} onChange={onChange} />;
    case "curve":
      return (
        <CurveEditor
          field={field}
          value={value}
          scale={scale}
          segments={link && { selected: link.selected, onSelect: link.onSelect }}
          onChange={onChange}
        />
      );
    case "parts":
      return (
        <PartsEditor
          field={field}
          value={value}
          points={link?.points}
          heightMm={scale}
          selected={link?.selected ?? 0}
          onSelect={link?.onSelect ?? (() => {})}
          onChange={onChange}
          renderField={(f, v, onItem) => <ParameterField field={f} value={v} onChange={onItem} />}
        />
      );
    default:
      return (
        <p className="param__hint">
          “{field.label}” has a type the form can't show yet.
        </p>
      );
  }
}
