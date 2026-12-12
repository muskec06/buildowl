import { useEffect, useRef } from "react";

import { useI18n } from "@/i18n";

import { useDesign } from "../DesignProvider";
import { palettes, type Palette } from "../tokens";
import { Tabs } from "./Overlays";
import { Table, Td, Th, Tr } from "./Table";

/** One series; `values` are the API's Decimal strings (null = masked or missing). */
export interface ChartSeries {
  key: string;
  label: string;
  values: (string | null)[];
  /** A reference series (e.g. baseline): dashed, in the muted text color, not a slot. */
  reference?: boolean;
}

export interface ChartProps {
  /** Accessible name of the figure (the card title usually). */
  label: string;
  /** Header of the category column in the table view. */
  categoryLabel: string;
  categories: string[];
  /** At most two series plus reference series: the validated categorical slots (D-097). */
  series: ChartSeries[];
  /** Text for a value: always from the Decimal string, never from a float. */
  format: (value: string) => string;
  horizontal?: boolean;
  height?: number;
  /** "line" for a cumulative curve (nulls leave a gap); default "bar". */
  kind?: "bar" | "line";
  /** Fixed top of the value axis (e.g. 100 for percentages). */
  max?: number;
}

const SLOTS: (keyof Palette)[] = ["chart1", "chart2"];

/** Slot of the n-th series, counting only non-reference series. */
function slotOf(series: ChartSeries[], n: number): keyof Palette {
  return SLOTS[series.slice(0, n).filter((s) => !s.reference).length] ?? SLOTS[0]!;
}

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Display-only position of a bar; labels and table cells use `format(value)` (D-097). */
function position(value: string | null): number | null {
  return value === null ? null : Number(value);
}

function ChartCanvas({ label, categories, series, format, horizontal, height, kind = "bar", max }: ChartProps) {
  const ref = useRef<HTMLDivElement>(null);
  const { theme } = useDesign();
  const { locale } = useI18n();

  useEffect(() => {
    const el = ref.current;
    // jsdom and very old browsers: no layout to draw into; the table view still works.
    if (!el || typeof ResizeObserver === "undefined") return;
    const p = palettes[theme];
    const color = (n: number) => (series[n]?.reference ? p.textMuted : p[slotOf(series, n)]);
    const compact = new Intl.NumberFormat(locale === "tr" ? "tr-TR" : "en-GB", { notation: "compact" });
    let disposed = false;
    let dispose = () => {};
    void import("./chartEngine").then(({ init }) => {
      if (disposed) return;
      const chart = init(el, undefined, { renderer: "svg" });
      const valueAxis = {
        type: "value" as const,
        ...(max !== undefined ? { min: 0, max } : {}),
        axisLabel: { color: p.textMuted, formatter: (v: number) => compact.format(v) },
        splitLine: { lineStyle: { color: p.border } },
      };
      const categoryAxis = {
        type: "category" as const,
        data: categories,
        axisLabel: { color: p.textMuted },
        axisLine: { lineStyle: { color: p.border } },
        axisTick: { show: false },
      };
      chart.setOption({
        animation: false,
        aria: { enabled: false },
        grid: { left: 8, right: 16, top: 12, bottom: 8, containLabel: true },
        xAxis: horizontal ? valueAxis : categoryAxis,
        yAxis: horizontal ? { ...categoryAxis, inverse: true } : valueAxis,
        tooltip: {
          trigger: "axis",
          axisPointer: kind === "line" ? { type: "line", lineStyle: { color: p.textMuted } } : { type: "shadow" },
          backgroundColor: p.surface,
          borderColor: p.border,
          textStyle: { color: p.text },
          formatter: (items: { dataIndex: number }[]) => {
            const i = items[0]?.dataIndex ?? 0;
            const rows = series
              .map((s, n) => {
                const v = s.values[i];
                const swatch = `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${color(n)};margin-right:6px"></span>`;
                return `<div>${swatch}${escapeHtml(s.label)}: <b>${v == null ? "—" : escapeHtml(format(v))}</b></div>`;
              })
              .join("");
            return `<div style="font-weight:600;margin-bottom:4px">${escapeHtml(categories[i] ?? "")}</div>${rows}`;
          },
        },
        series: series.map((s, n) =>
          kind === "line"
            ? {
                type: "line",
                name: s.label,
                data: s.values.map(position),
                showSymbol: false,
                symbol: "circle",
                symbolSize: 8,
                connectNulls: false,
                lineStyle: { width: 2, color: color(n), type: s.reference ? "dashed" : "solid" },
                itemStyle: { color: color(n), borderColor: p.surface, borderWidth: 2 },
                z: s.reference ? 1 : 2,
              }
            : {
                type: "bar",
                name: s.label,
                data: s.values.map(position),
                barMaxWidth: 24,
                barGap: "0%",
                itemStyle: {
                  color: color(n),
                  // 1px surface ring on each bar = 2px gap between adjacent bars
                  borderColor: p.surface,
                  borderWidth: 1,
                  borderRadius: horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0],
                },
              },
        ),
      });
      const observer = new ResizeObserver(() => chart.resize());
      observer.observe(el);
      dispose = () => {
        observer.disconnect();
        chart.dispose();
      };
    });
    return () => {
      disposed = true;
      dispose();
    };
  }, [theme, locale, categories, series, format, horizontal, kind, max]);

  return (
    <div>
      {series.length > 1 && (
        <ul className="mb-2 flex flex-wrap gap-4 text-xs text-fg-muted">
          {series.map((s, n) => (
            <li key={s.key} className="flex items-center gap-1.5">
              {s.reference ? (
                <span aria-hidden className="inline-block w-4 border-t-2 border-dashed" style={{ borderColor: palettes[theme].textMuted }} />
              ) : (
                <span aria-hidden className="inline-block size-2.5 rounded-sm" style={{ background: palettes[theme][slotOf(series, n)] }} />
              )}
              {s.label}
            </li>
          ))}
        </ul>
      )}
      <div ref={ref} role="img" aria-label={label} style={{ height: height ?? 260 }} />
    </div>
  );
}

function ChartTable({ categoryLabel, categories, series, format }: ChartProps) {
  return (
    <Table>
      <thead>
        <Tr>
          <Th>{categoryLabel}</Th>
          {series.map((s) => (
            <Th key={s.key} numeric>
              {s.label}
            </Th>
          ))}
        </Tr>
      </thead>
      <tbody>
        {categories.map((c, i) => (
          <Tr key={`${c}-${i}`}>
            <Td>{c}</Td>
            {series.map((s) => {
              const v = s.values[i];
              return (
                <Td key={s.key} numeric data-series={s.key}>
                  {v == null ? "—" : format(v)}
                </Td>
              );
            })}
          </Tr>
        ))}
      </tbody>
    </Table>
  );
}

/** Bar or line chart with a table view (accessibility: identity never by color alone). */
export function Chart(props: ChartProps) {
  const { t } = useI18n();
  return (
    <Tabs
      tabs={[
        { value: "chart", label: t("chart.view.chart"), content: <div className="pt-3"><ChartCanvas {...props} /></div> },
        { value: "table", label: t("chart.view.table"), content: <div className="pt-3"><ChartTable {...props} /></div> },
      ]}
    />
  );
}
