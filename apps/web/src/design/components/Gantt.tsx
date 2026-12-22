import { useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { flushSync } from "react-dom";

import { useI18n, type Locale } from "@/i18n";

import { cn } from "../cn";
import { formatDate } from "../format";

/** One activity. Dates are calendar dates "2027-01-04"; finish is the last working day. */
export interface GanttRow {
  id: string;
  code: string;
  name: string;
  start: string | null;
  finish: string | null;
  baselineStart?: string | null;
  baselineFinish?: string | null;
  actualStart?: string | null;
  actualFinish?: string | null;
  critical?: boolean;
  /** Duration 0: drawn as a diamond on `finish`. */
  milestone?: boolean;
  /** Indent level (outline). */
  level?: number;
}

export interface GanttLink {
  id: string;
  from: string;
  to: string;
  kind: "FS" | "SS" | "FF";
}

export type GanttScale = "day" | "week" | "month";

export interface GanttProps {
  /** Accessible name of the chart. */
  label: string;
  rows: GanttRow[];
  links?: GanttLink[];
  scale: GanttScale;
  onScaleChange?: (scale: GanttScale) => void;
  /** "Today" line; defaults to no line. */
  today?: string;
  selectedId?: string | null;
  /** Enter / double click on a row. */
  onOpen?: (id: string) => void;
  onSelect?: (id: string) => void;
  /** Drag a bar or press ←/→ on a row: the requested new start (calendar date). */
  onMove?: (id: string, start: string) => void;
}

const DAY_MS = 86_400_000;
const ROW = 36;
const HEAD = 44;
const LABEL_WIDTH = 256;
/** Longer programs draw only the rows near the visible part. */
const DRAW_ALL = 100;
const MARGIN = 20;
const DAY_WIDTH: Record<GanttScale, number> = { day: 28, week: 12, month: 4 };
const SCALES: GanttScale[] = ["day", "week", "month"];

/** "2027-01-04" -> days since 1970-01-01 (UTC, no time zone shift). */
export function dayNumber(iso: string): number {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return Date.UTC(y!, m! - 1, d!) / DAY_MS;
}

export function isoFromDay(day: number): string {
  return new Date(day * DAY_MS).toISOString().slice(0, 10);
}

export function addDays(iso: string, days: number): string {
  return isoFromDay(dayNumber(iso) + days);
}

/** First and last calendar day shown: every date of the rows (and today), with a margin. */
export function ganttRange(rows: GanttRow[], today?: string): { first: number; last: number } {
  const days: number[] = [];
  for (const r of rows) {
    for (const d of [r.start, r.finish, r.baselineStart, r.baselineFinish, r.actualStart, r.actualFinish]) {
      if (d) days.push(dayNumber(d));
    }
  }
  if (today) days.push(dayNumber(today));
  if (days.length === 0) {
    const base = today ? dayNumber(today) : 0;
    return { first: base - 3, last: base + 30 };
  }
  return { first: Math.min(...days) - 3, last: Math.max(...days) + 7 };
}

export interface GanttTick {
  day: number;
  label: string;
  major: boolean;
}

/** Header ticks: every day (month name on the 1st), Mondays, or month starts. */
export function ganttTicks(first: number, last: number, scale: GanttScale, locale: Locale): GanttTick[] {
  const tag = locale === "tr" ? "tr-TR" : "en-GB";
  const month = new Intl.DateTimeFormat(tag, { timeZone: "UTC", month: "short", year: "numeric" });
  const english = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "2-digit", month: "short" });
  const short = (d: Date) =>
    locale === "tr"
      ? `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}`
      : english.format(d);
  const ticks: GanttTick[] = [];
  for (let day = first; day <= last; day++) {
    const date = new Date(day * DAY_MS);
    const dom = date.getUTCDate();
    if (scale === "day") {
      ticks.push({ day, label: String(dom), major: dom === 1 || day === first });
    } else if (scale === "week") {
      if (date.getUTCDay() === 1) ticks.push({ day, label: short(date), major: dom <= 7 });
    } else if (dom === 1) {
      ticks.push({ day, label: month.format(date), major: date.getUTCMonth() === 0 });
    }
  }
  return ticks;
}

function weekend(day: number): boolean {
  const wd = new Date(day * DAY_MS).getUTCDay();
  return wd === 0 || wd === 6;
}

interface Drag {
  id: string;
  x: number;
  dx: number;
}

function describe(r: GanttRow, locale: Locale, t: (k: "gantt.critical" | "gantt.baseline" | "gantt.actual") => string) {
  const span = (a?: string | null, b?: string | null) =>
    a && b ? `${formatDate(a, locale)} – ${formatDate(b, locale)}` : a ? formatDate(a, locale) : "";
  const parts = [`${r.code} ${r.name}`, span(r.start, r.finish)];
  if (r.baselineStart) parts.push(`${t("gantt.baseline")}: ${span(r.baselineStart, r.baselineFinish)}`);
  if (r.actualStart) parts.push(`${t("gantt.actual")}: ${span(r.actualStart, r.actualFinish)}`);
  if (r.critical) parts.push(t("gantt.critical"));
  return parts.filter(Boolean).join(" · ");
}

/** Gantt chart: planned bars, thin baseline, actual fill, links, today line (design system).
 * Rows are a roving-focus list: ↑/↓ move, Enter opens, ←/→ ask to move the start one day. */
export function Gantt({ label, rows, links = [], scale, onScaleChange, today, selectedId, onOpen, onSelect, onMove }: GanttProps) {
  const { t, locale } = useI18n();
  const [focus, setFocus] = useState(0);
  const [drag, setDrag] = useState<Drag | null>(null);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const dayWidth = DAY_WIDTH[scale];
  const { first, last } = useMemo(() => {
    const range = ganttRange(rows, today);
    // Room for the last header label of the coarser scales.
    return { first: range.first, last: range.last + { day: 0, week: 7, month: 30 }[scale] };
  }, [rows, today, scale]);
  const ticks = useMemo(() => ganttTicks(first, last, scale, locale), [first, last, scale, locale]);
  const width = (last - first + 1) * dayWidth;
  const height = rows.length * ROW;
  const x = (iso: string) => (dayNumber(iso) - first) * dayWidth;
  const index = new Map(rows.map((r, i) => [r.id, i]));

  // Rows on screen, in steps of MARGIN so that scrolling rarely draws again.
  const [near, setNear] = useState(0);
  const step = (row: number) => Math.floor(row / MARGIN) * MARGIN;
  const all = rows.length <= DRAW_ALL;
  const from = all ? 0 : Math.max(0, Math.min(near, rows.length) - MARGIN);
  const to = all ? rows.length : Math.min(rows.length, near + Math.ceil(window.innerHeight / ROW) + 2 * MARGIN);
  const drawn = rows.slice(from, to);
  const tabStop = Math.max(from, Math.min(to - 1, focus));

  function focusRow(i: number) {
    const next = Math.max(0, Math.min(rows.length - 1, i));
    flushSync(() => {
      setFocus(next);
      if (next < from || next >= to) setNear(step(next));
    });
    buttons.current[next]?.focus();
  }

  function onKey(e: KeyboardEvent, i: number, r: GanttRow) {
    if (e.key === "ArrowDown") focusRow(i + 1);
    else if (e.key === "ArrowUp") focusRow(i - 1);
    else if (e.key === "Home") focusRow(0);
    else if (e.key === "End") focusRow(rows.length - 1);
    else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && onMove && r.start) {
      onMove(r.id, addDays(r.start, e.key === "ArrowLeft" ? -1 : 1));
    } else return;
    e.preventDefault();
  }

  function startDrag(e: PointerEvent, r: GanttRow) {
    if (!onMove || !r.start) return;
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
    setDrag({ id: r.id, x: e.clientX, dx: 0 });
  }

  function endDrag(r: GanttRow) {
    if (!drag || drag.id !== r.id) return;
    const days = Math.round(drag.dx / dayWidth);
    setDrag(null);
    if (days !== 0 && r.start && onMove) onMove(r.id, addDays(r.start, days));
  }

  function arrow(link: GanttLink) {
    const a = rows[index.get(link.from) ?? -1];
    const b = rows[index.get(link.to) ?? -1];
    const [i, j] = [index.get(link.from) ?? -1, index.get(link.to) ?? -1];
    if (Math.max(i, j) < from || Math.min(i, j) >= to) return null;
    if (!a?.start || !a.finish || !b?.start || !b.finish) return null;
    const ay = (index.get(link.from)! + 0.5) * ROW;
    const by = (index.get(link.to)! + 0.5) * ROW;
    // A milestone's diamond is centred on the end of its day; links touch its tips.
    const begin = (r: GanttRow) => (r.milestone ? x(r.finish!) + dayWidth - 8 : x(r.start!));
    const end = (r: GanttRow) => x(r.finish!) + dayWidth + (r.milestone ? 8 : 0);
    const x1 = link.kind === "SS" ? begin(a) : end(a);
    const x2 = link.kind === "FF" ? end(b) : begin(b);
    const out = link.kind === "SS" ? x1 - 6 : x1 + 6;
    const into = link.kind === "FF" ? x2 + 6 : x2 - 6;
    const midY = by > ay ? by - ROW / 2 : by + ROW / 2;
    const d = `M${x1},${ay} H${out} V${midY} H${into} V${by} H${x2}`;
    return <path key={link.id} d={d} fill="none" stroke="var(--bo-text-muted)" strokeWidth={1.25} markerEnd="url(#gantt-arrow)" />;
  }

  return (
    <figure className="min-w-0 rounded-md border border-border bg-surface" aria-label={label}>
      {onScaleChange && (
        <div className="flex items-center justify-end gap-1 border-b border-border p-2" role="group" aria-label={t("gantt.scale")}>
          {SCALES.map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={s === scale}
              onClick={() => onScaleChange(s)}
              className={cn(
                "rounded px-2.5 py-1 text-xs focus-visible:outline-2 focus-visible:outline-focus",
                s === scale ? "bg-brand text-brand-fg" : "text-fg-muted hover:bg-muted",
              )}
            >
              {t(`gantt.scale.${s}`)}
            </button>
          ))}
        </div>
      )}
      <div className="relative max-h-[70vh] overflow-auto" onScroll={(e) => setNear(step(e.currentTarget.scrollTop / ROW))}>
        <div className="flex" style={{ width: LABEL_WIDTH + width }}>
          {/* Labels: sticky on the left. */}
          <div className="sticky left-0 z-20 shrink-0 border-r border-border bg-surface" style={{ width: LABEL_WIDTH }}>
            <div className="sticky top-0 z-30 flex items-end border-b border-border bg-surface px-3 pb-1 text-xs text-fg-muted" style={{ height: HEAD }}>
              {t("gantt.activity")}
            </div>
            <ul aria-label={label} style={{ height, paddingTop: from * ROW }}>
              {drawn.map((r, n) => [r, from + n] as const).map(([r, i]) => (
                <li key={r.id} style={{ height: ROW }} aria-setsize={rows.length} aria-posinset={i + 1}>
                  <button
                    ref={(el) => {
                      buttons.current[i] = el;
                    }}
                    type="button"
                    tabIndex={i === tabStop ? 0 : -1}
                    aria-current={r.id === selectedId ? "true" : undefined}
                    aria-label={describe(r, locale, t)}
                    onFocus={() => setFocus(i)}
                    onClick={() => onSelect?.(r.id)}
                    onDoubleClick={() => onOpen?.(r.id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && onOpen) {
                        e.preventDefault();
                        onOpen(r.id);
                      } else onKey(e, i, r);
                    }}
                    className={cn(
                      "flex h-full w-full items-center gap-2 border-b border-border px-3 text-left text-sm focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus",
                      r.id === selectedId ? "bg-brand-soft" : "hover:bg-muted",
                    )}
                    style={{ paddingLeft: 12 + (r.level ?? 0) * 14 }}
                  >
                    <span className="shrink-0 font-mono text-xs text-fg-muted">{r.code}</span>{" "}
                    <span className={cn("truncate", r.critical && "font-medium")}>{r.name}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>

          {/* Timeline. */}
          <div className="shrink-0" style={{ width }}>
            <svg width={width} height={HEAD} className="sticky top-0 z-10 block bg-surface" aria-hidden>
              {ticks.map((tick) => (
                <g key={tick.day} transform={`translate(${(tick.day - first) * dayWidth},0)`}>
                  <line y1={tick.major ? 0 : HEAD - 14} y2={HEAD} stroke="var(--bo-border)" />
                  <text x={scale === "day" ? dayWidth / 2 : 4} y={HEAD - 6} fontSize={11} fill="var(--bo-text-muted)" textAnchor={scale === "day" ? "middle" : "start"}>
                    {tick.label}
                  </text>
                  {scale === "day" && tick.major && (
                    <text x={2} y={14} fontSize={11} fill="var(--bo-text)">
                      {new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { timeZone: "UTC", month: "short", year: "numeric" }).format(new Date(tick.day * DAY_MS))}
                    </text>
                  )}
                </g>
              ))}
              <line x2={width} y1={HEAD - 0.5} y2={HEAD - 0.5} stroke="var(--bo-border)" />
            </svg>
            <svg width={width} height={height} className="block" role="img" aria-label={label} data-testid="gantt-plot">
              <defs>
                <marker id="gantt-arrow" viewBox="0 0 8 8" refX={7} refY={4} markerWidth={7} markerHeight={7} orient="auto-start-reverse">
                  <path d="M0,0 L8,4 L0,8 z" fill="var(--bo-text-muted)" />
                </marker>
              </defs>
              {scale === "day" &&
                Array.from({ length: last - first + 1 }, (_, k) => first + k)
                  .filter(weekend)
                  .map((day) => <rect key={day} x={(day - first) * dayWidth} width={dayWidth} height={height} fill="var(--bo-surface-muted)" />)}
              {drawn.map((r, n) => [r, from + n] as const).map(([r, i]) => (
                <line key={r.id} x2={width} y1={(i + 1) * ROW - 0.5} y2={(i + 1) * ROW - 0.5} stroke="var(--bo-border)" />
              ))}
              {links.map(arrow)}
              {drawn.map((r, n) => {
                const i = from + n;
                if (!r.start || !r.finish) return null;
                const offset = drag?.id === r.id ? drag.dx : 0;
                const x0 = x(r.start) + offset;
                const w = Math.max(x(r.finish) - x(r.start) + dayWidth, 2);
                const y = i * ROW;
                const tone = r.critical ? "danger" : "brand";
                const moving = onMove ? "cursor-grab" : undefined;
                const handlers = {
                  onPointerDown: (e: PointerEvent) => startDrag(e, r),
                  onPointerMove: (e: PointerEvent) => drag?.id === r.id && setDrag({ ...drag, dx: e.clientX - drag.x }),
                  onPointerUp: () => endDrag(r),
                  onPointerCancel: () => setDrag(null),
                  onClick: () => onSelect?.(r.id),
                  onDoubleClick: () => onOpen?.(r.id),
                };
                return (
                  <g key={r.id} data-testid={`gantt-bar-${r.code}`} data-critical={r.critical ? "true" : undefined}>
                    <title>{describe(r, locale, t)}</title>
                    {r.baselineStart && r.baselineFinish && (
                      <rect
                        x={x(r.baselineStart)}
                        y={y + ROW - 9}
                        width={Math.max(x(r.baselineFinish) - x(r.baselineStart) + dayWidth, 2)}
                        height={3}
                        rx={1.5}
                        fill="var(--bo-text-muted)"
                        data-testid={`gantt-baseline-${r.code}`}
                      />
                    )}
                    {r.milestone ? (
                      <path
                        d={`M${x0 + dayWidth},${y + 9} l8,9 l-8,9 l-8,-9 z`}
                        fill={`var(--bo-${tone})`}
                        stroke="var(--bo-surface)"
                        strokeWidth={2}
                        className={moving}
                        {...handlers}
                      />
                    ) : (
                      <>
                        <rect x={x0} y={y + 8} width={w} height={ROW - 20} rx={4} fill={`var(--bo-${tone}-soft)`} stroke={`var(--bo-${tone})`} strokeWidth={1.5} className={moving} {...handlers} />
                        {r.actualStart && (
                          <rect
                            x={x(r.actualStart)}
                            y={y + 11}
                            width={Math.max(x(r.actualFinish ?? today ?? r.actualStart) - x(r.actualStart) + dayWidth, 2)}
                            height={ROW - 26}
                            rx={2}
                            fill={`var(--bo-${tone})`}
                            pointerEvents="none"
                            data-testid={`gantt-actual-${r.code}`}
                          />
                        )}
                      </>
                    )}
                  </g>
                );
              })}
              {today && dayNumber(today) >= first && dayNumber(today) <= last && (
                <line
                  x1={x(today) + dayWidth / 2}
                  x2={x(today) + dayWidth / 2}
                  y2={height}
                  stroke="var(--bo-warning)"
                  strokeWidth={2}
                  strokeDasharray="4 3"
                  data-testid="gantt-today"
                />
              )}
            </svg>
          </div>
        </div>
      </div>
      <figcaption className="flex flex-wrap gap-4 border-t border-border px-3 py-2 text-xs text-fg-muted">
        <Legend swatch="border-brand bg-brand-soft" text={t("gantt.planned")} />
        <Legend swatch="border-danger bg-danger-soft" text={t("gantt.critical")} />
        <Legend swatch="h-1 border-0 bg-fg-muted" text={t("gantt.baseline")} />
        <Legend swatch="border-brand bg-brand" text={t("gantt.actual")} />
        {today && <Legend swatch="h-0 w-4 border-t-2 border-dashed border-warning" text={t("gantt.today")} />}
      </figcaption>
    </figure>
  );
}

function Legend({ swatch, text }: { swatch: string; text: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden className={cn("inline-block h-2.5 w-4 rounded-sm border", swatch)} />
      {text}
    </span>
  );
}
