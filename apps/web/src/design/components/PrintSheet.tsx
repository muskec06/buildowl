import type { ReactNode } from "react";
import { createPortal } from "react-dom";

import { useI18n } from "@/i18n";

import { cn } from "../cn";

import { DateText } from "./Values";

export interface PrintSignature {
  role: string;
  name?: string | null;
  /** When it was approved in the system. */
  at?: string | null;
}

/**
 * A4 copy of a document, on paper only: while it is mounted, printing shows the sheet and
 * nothing else of the screen (`.bo-print` in index.css). Always black on white.
 */
export function PrintSheet({
  issuer,
  project,
  heading,
  number,
  notice,
  party,
  signatures,
  children,
}: {
  issuer: string;
  project: string;
  heading: string;
  number: string | null;
  /** Printed large when the paper must not be taken for an approved document. */
  notice?: string | null;
  party: { role: string; name: string; taxNo?: string | null; address?: string | null };
  signatures: PrintSignature[];
  children: ReactNode;
}) {
  const { t } = useI18n();
  return createPortal(
    <article className="bo-print space-y-5 text-[10pt] leading-snug" data-testid="print-sheet">
      <header className="flex items-start justify-between gap-6 border-b-2 border-black pb-3">
        <div className="min-w-0">
          <p className="text-[13pt] font-semibold">{issuer}</p>
          <p>{project}</p>
        </div>
        <div className="shrink-0 text-right">
          <h1 className="text-[13pt] font-semibold">{heading}</h1>
          <p>{number ?? t("doc.number.pending")}</p>
        </div>
      </header>
      {notice && <p className="border-2 border-black px-3 py-2 text-center text-[12pt] font-semibold">{notice}</p>}
      <section>
        <p className="text-[8pt] uppercase">{party.role}</p>
        <p className="font-semibold">{party.name}</p>
        {party.taxNo && (
          <p>
            {t("print.tax_no")}: {party.taxNo}
          </p>
        )}
        {party.address && <p className="whitespace-pre-line">{party.address}</p>}
      </section>
      {children}
      <section className="grid break-before-avoid break-inside-avoid grid-cols-3 gap-4 pt-4">
        {signatures.map((s, i) => (
          <div key={i} className="flex h-32 break-inside-avoid flex-col border border-black p-2">
            <p className="text-[8pt] uppercase">{s.role}</p>
            <p className="font-semibold">{s.name}</p>
            {s.at && (
              <p className="text-[8pt]">
                {t("print.approved_at")}: <DateText value={s.at} />
              </p>
            )}
            <p className="mt-auto text-[8pt]">{t("print.signature")}</p>
          </div>
        ))}
      </section>
    </article>,
    window.document.body,
  );
}

/** Label and value pairs; empty values are left out. */
export function PrintFields({ items }: { items: { label: string; value: ReactNode }[] }) {
  const shown = items.filter((i) => i.value !== null && i.value !== undefined && i.value !== "" && i.value !== false);
  if (shown.length === 0) return null;
  return (
    <dl className="grid break-inside-avoid grid-cols-3 gap-x-6 gap-y-2">
      {shown.map((i) => (
        <div key={i.label}>
          <dt className="text-[8pt]">{i.label}</dt>
          <dd className="font-semibold whitespace-pre-line">{i.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export interface PrintColumn {
  label: string;
  numeric?: boolean;
}

/** The header repeats on every page and no row is split between two. */
export function PrintTable({
  columns,
  rows,
}: {
  columns: PrintColumn[];
  rows: { key: string; cells: ReactNode[]; strong?: boolean }[];
}) {
  return (
    <table className="w-full border-collapse">
      <thead className="table-header-group">
        <tr>
          {columns.map((c) => (
            <th key={c.label} scope="col" className={cn("border border-black px-2 py-1 text-[8pt] font-semibold", c.numeric ? "text-right" : "text-left")}>
              {c.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key} className={cn("break-inside-avoid", r.strong && "font-semibold")}>
            {r.cells.map((cell, i) => (
              <td key={i} className={cn("border border-black px-2 py-1 align-top", columns[i]?.numeric && "text-right whitespace-nowrap tabular-nums")}>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
