import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { addPoint, movePoint, removePoint, sampleCurve, type Limits } from "../curve";
import { formatNumber, parseNumber, sameValue, type CurveField, type Points, type Value } from "../schema";

// The editor draws the vase in section: the axis in the middle, height going up, radius going out.
// The right-hand dots are the control points (drag them); the left side mirrors the shape.
const W = 260;
const H = 300;
const MARGIN_X = 30;
const MARGIN_Y = 18;
const PLOT_H = H - 2 * MARGIN_Y;
const AXIS_X = W / 2;
const BASE_Y = H - MARGIN_Y;
const GRID_MM = 10;

type Props = {
  field: CurveField;
  value: Value | undefined;
  /** The height in mm that a height of 1 stands for (labels only); % is shown when unknown. */
  scale?: number;
  /** When the vase is styled part by part: the bands between the points are clickable and the selected part is shaded. */
  segments?: { selected: number; onSelect: (index: number) => void };
  onChange: (value: Value) => void;
};

/** A number box that only applies what was typed on Enter or blur, so typing "3" on the way to "35" is fine. */
function DraftNumber({ value, label, disabled, onCommit }: { value: number; label: string; disabled?: boolean; onCommit: (n: number) => void }) {
  const text = formatNumber(value, 0.1);
  const [draft, setDraft] = useState(text);
  useEffect(() => setDraft(text), [text]);
  const commit = () => {
    const n = parseNumber(draft);
    if (n !== null) onCommit(n);
    setDraft(text);
  };
  return (
    <input
      className="param__number curve__input"
      type="text"
      inputMode="decimal"
      aria-label={label}
      value={draft}
      disabled={disabled}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === "Enter" && commit()}
    />
  );
}

export default function CurveEditor({ field, value, scale, segments, onChange }: Props) {
  const uid = useId();
  const svg = useRef<SVGSVGElement>(null);
  const dragging = useRef<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

  const points: Points = Array.isArray(value) ? (value as Points) : field.def;
  const last = points.length - 1;
  const limits: Limits = { rMin: field.rMin, rMax: field.rMax, minPoints: field.minPoints, maxPoints: field.maxPoints };
  const unit = scale ? "mm" : "%";
  const heightOf = (t: number) => (scale ? t * scale : t * 100);

  const pxPerMm = (W / 2 - MARGIN_X) / field.rMax;
  const x = (r: number) => AXIS_X + r * pxPerMm;
  const y = (t: number) => BASE_Y - t * PLOT_H;

  const samples = sampleCurve(points);
  const right = samples.map(([t, r]) => `${x(r).toFixed(1)} ${y(t).toFixed(1)}`);
  const left = samples.map(([t, r]) => `${x(-r).toFixed(1)} ${y(t).toFixed(1)}`).reverse();
  const outline = `M${right.join(" L")} L${left.join(" L")} Z`;

  const set = (next: Points) => onChange(next);
  const move = (i: number, t: number, r: number) => set(movePoint(points, i, t, r, limits));

  const pointerToCurve = (e: PointerEvent) => {
    const box = svg.current!.getBoundingClientRect();
    const px = ((e.clientX - box.left) * W) / box.width;
    const py = ((e.clientY - box.top) * H) / box.height;
    return { t: (BASE_Y - py) / PLOT_H, r: (px - AXIS_X) / pxPerMm };
  };

  const onPointerDown = (i: number) => (e: PointerEvent) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    dragging.current = i;
    setSelected(i);
  };
  const onPointerMove = (i: number) => (e: PointerEvent) => {
    if (dragging.current !== i) return;
    const { t, r } = pointerToCurve(e);
    move(i, t, r);
  };
  const stopDrag = () => {
    dragging.current = null;
  };

  const onKeyDown = (i: number) => (e: KeyboardEvent) => {
    const [t, r] = points[i];
    const big = e.shiftKey;
    const dr = big ? 5 : 0.5;
    const dt = big ? 0.05 : 0.01;
    switch (e.key) {
      case "ArrowRight": move(i, t, r + dr); break;
      case "ArrowLeft": move(i, t, r - dr); break;
      case "ArrowUp": move(i, t + dt, r); break;
      case "ArrowDown": move(i, t - dt, r); break;
      case "Delete":
      case "Backspace": {
        const next = removePoint(points, i, limits);
        if (next !== points) {
          set(next);
          setSelected(null);
        }
        break;
      }
      default: return;
    }
    e.preventDefault();
  };

  const ticksR: number[] = [];
  for (let r = GRID_MM; r <= field.rMax; r += GRID_MM) ticksR.push(r);
  const pointName = (i: number) => `Point ${i + 1} of ${points.length}${i === 0 ? ", base" : i === last ? ", top" : ""}`;
  const canAdd = addPoint(points, limits) !== null;
  const atDefault = sameValue(points, field.def);

  return (
    <div className="param curve">
      <div className="param__row">
        <span className="param__label" id={`${uid}-l`}>
          {field.label}
        </span>
        <span className="curve__actions">
          <button
            type="button"
            className="btn btn--ghost btn--inline"
            disabled={!canAdd}
            onClick={() => {
              const next = addPoint(points, limits);
              if (next) set(next);
            }}
          >
            Add point
          </button>
          <button type="button" className="btn btn--ghost btn--inline" disabled={atDefault} onClick={() => set(field.def)}>
            Reset curve
          </button>
        </span>
      </div>

      <svg
        ref={svg}
        className="curve__svg"
        viewBox={`0 0 ${W} ${H}`}
        role="group"
        aria-labelledby={`${uid}-l`}
        aria-describedby={`${uid}-h`}
      >
        <rect className="curve__bg" x="0" y="0" width={W} height={H} rx="6" />
        {ticksR.map((r) => (
          <g key={r}>
            <line className="curve__grid" x1={x(r)} y1={MARGIN_Y} x2={x(r)} y2={BASE_Y} />
            <line className="curve__grid" x1={x(-r)} y1={MARGIN_Y} x2={x(-r)} y2={BASE_Y} />
            <text className="curve__tick" x={x(r)} y={BASE_Y + 12} textAnchor="middle">
              {r}
            </text>
          </g>
        ))}
        {[0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <line className="curve__grid" x1={MARGIN_X - 6} y1={y(t)} x2={W - MARGIN_X + 6} y2={y(t)} />
            <text className="curve__tick" x={MARGIN_X - 8} y={y(t) + 3} textAnchor="end">
              {Math.round(heightOf(t))}
            </text>
          </g>
        ))}
        <line className="curve__base" x1={MARGIN_X - 6} y1={BASE_Y} x2={W - MARGIN_X + 6} y2={BASE_Y} />
        <line className="curve__axis" x1={AXIS_X} y1={MARGIN_Y - 6} x2={AXIS_X} y2={BASE_Y} />
        {segments &&
          points.slice(0, -1).map(([t0], i) => {
            const top = y(points[i + 1][0]);
            return (
              <g key={`band${i}`}>
                <rect
                  className={`curve__band${segments.selected === i ? " curve__band--selected" : ""}`}
                  x={MARGIN_X - 6}
                  y={top}
                  width={W - 2 * MARGIN_X + 12}
                  height={y(t0) - top}
                  aria-hidden="true"
                  onPointerDown={() => segments.onSelect(i)}
                />
                <text className={`curve__partlabel${segments.selected === i ? " curve__partlabel--selected" : ""}`} x={W - 13} y={(top + y(t0)) / 2 + 4} textAnchor="middle">
                  {i + 1}
                </text>
              </g>
            );
          })}
        <path className="curve__shape" d={outline} />
        {points.map(([t, r], i) => (
          <circle key={`m${i}`} className="curve__mirror" cx={x(-r)} cy={y(t)} r="3" />
        ))}
        {points.map(([t, r], i) => (
          <g
            key={i}
            className={`curve__handle${selected === i ? " curve__handle--selected" : ""}`}
            role="slider"
            tabIndex={0}
            aria-label={pointName(i)}
            aria-valuemin={field.rMin}
            aria-valuemax={field.rMax}
            aria-valuenow={r}
            aria-valuetext={`radius ${formatNumber(r, 0.1)} mm at height ${formatNumber(heightOf(t), 0.1)} ${unit}`}
            onPointerDown={onPointerDown(i)}
            onPointerMove={onPointerMove(i)}
            onPointerUp={stopDrag}
            onPointerCancel={stopDrag}
            onKeyDown={onKeyDown(i)}
            onFocus={() => setSelected(i)}
          >
            <circle className="curve__hit" cx={x(r)} cy={y(t)} r="15" />
            <circle className="curve__dot" cx={x(r)} cy={y(t)} r="6" />
          </g>
        ))}
        <text className="curve__tick" x={W - 4} y={H - 4} textAnchor="end">
          radius mm
        </text>
        <text className="curve__tick" x="4" y="10">
          {unit}
        </text>
      </svg>

      <p id={`${uid}-h`} className="param__hint">
        Drag a dot, or focus it and use the arrow keys (Shift for bigger steps; Delete removes an inner point). The
        table below sets exact values.
        {segments && " Click a numbered band to choose which part the part settings show."}
      </p>

      <table className="curve__table">
        <thead>
          <tr>
            <th scope="col">Point</th>
            <th scope="col">Height ({unit})</th>
            <th scope="col">Radius (mm)</th>
            <th scope="col">
              <span className="sr-only">Remove</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {points.map(([t, r], i) => {
            const inner = i > 0 && i < last;
            return (
              <tr key={i} className={selected === i ? "curve__row--selected" : undefined}>
                <th scope="row">{i === 0 ? "Base" : i === last ? "Top" : i + 1}</th>
                <td>
                  <DraftNumber
                    value={heightOf(t)}
                    label={`${pointName(i)} height in ${unit}`}
                    disabled={!inner}
                    onCommit={(n) => move(i, scale ? n / scale : n / 100, r)}
                  />
                </td>
                <td>
                  <DraftNumber value={r} label={`${pointName(i)} radius in mm`} onCommit={(n) => move(i, t, n)} />
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn--ghost btn--inline"
                    disabled={!inner || points.length <= field.minPoints}
                    aria-label={`Remove ${pointName(i)}`}
                    onClick={() => {
                      set(removePoint(points, i, limits));
                      setSelected(null);
                    }}
                  >
                    Remove
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
