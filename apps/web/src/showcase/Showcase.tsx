import { FileText, Info, Moon, Plus, Save, Sun } from "lucide-react";
import { createColumnHelper } from "@tanstack/react-table";
import { useMemo, useState } from "react";
import { z } from "zod";

import {
  Badge,
  Button,
  Card,
  DataTable,
  DateInput,
  DateText,
  DocumentHeaderView,
  Dialog,
  DialogClose,
  EmptyState,
  Field,
  formatDate,
  Gantt,
  type GanttLink,
  type GanttRow,
  type GanttScale,
  FileButton,
  ImageGrid,
  Input,
  MoneyInput,
  MoneyText,
  PercentText,
  Select,
  Skeleton,
  StatusBadge,
  Table,
  Tabs,
  Td,
  Textarea,
  compareDecimal,
  emptyViewState,
  type DocumentAction,
  type HeaderDocument,
  Th,
  Tooltip,
  Tr,
  palettes,
  useDesign,
  useToast,
} from "@/design";
import { ApiError } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useI18n, type Locale, type MessageKey } from "@/i18n";

type Status = "draft" | "pending" | "approved" | "cancelled";

/** Fictional sample rows (never real company data). */
const ROWS: {
  no: string;
  party: string;
  unit: MessageKey;
  amount: string | null;
  completion: string;
  end: string;
  status: Status;
}[] = [
  { no: "SOZ-2026-0001", party: "Örnek Taşeron 1", unit: "unit.ins", amount: "12450000.00", completion: "0.6412", end: "2027-03-31", status: "approved" },
  { no: "SOZ-2026-0002", party: "Örnek Taşeron 2", unit: "unit.mek", amount: "3875500.50", completion: "0.2190", end: "2026-12-15", status: "pending" },
  { no: "SOZ-2026-0003", party: "Örnek Taşeron 3", unit: "unit.elk", amount: "985000.00", completion: "1.0350", end: "2026-10-01", status: "draft" },
  { no: "SOZ-2026-0004", party: "Örnek Taşeron 4", unit: "unit.ins", amount: null, completion: "0", end: "2027-06-30", status: "cancelled" },
];

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-xs font-semibold tracking-wider text-fg-muted uppercase">{title}</h2>
      {children}
    </section>
  );
}

function Toolbar() {
  const { theme, setTheme, density, setDensity } = useDesign();
  const { t, locale, setLocale } = useI18n();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button
        variant="secondary"
        size="sm"
        icon={theme === "light" ? <Moon className="size-4" aria-hidden /> : <Sun className="size-4" aria-hidden />}
        onClick={() => setTheme(theme === "light" ? "dark" : "light")}
      >
        {t(theme === "light" ? "theme.dark" : "theme.light")}
      </Button>
      <Button variant="secondary" size="sm" onClick={() => setDensity(density === "compact" ? "comfortable" : "compact")}>
        {t(density === "compact" ? "density.comfortable" : "density.compact")}
      </Button>
      <Button variant="ghost" size="sm" onClick={() => setLocale((locale === "tr" ? "en" : "tr") as Locale)}>
        {t(locale === "tr" ? "language.en" : "language.tr")}
      </Button>
    </div>
  );
}

function Swatches() {
  const { theme } = useDesign();
  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-9">
      {Object.entries(palettes[theme]).map(([name, hex]) => (
        <div key={name} className="overflow-hidden rounded-md border border-border bg-surface">
          <div className="h-10" style={{ background: hex }} />
          <div className="px-2 py-1">
            <p className="truncate text-xs font-medium text-fg">{name}</p>
            <p className="font-mono text-[11px] text-fg-muted">{hex}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function SampleList() {
  const { t } = useI18n();
  return (
    <Table>
      <thead>
        <tr>
          <Th>{t("field.contract_no")}</Th>
          <Th>{t("field.party")}</Th>
          <Th>{t("field.unit")}</Th>
          <Th numeric>{t("field.amount")}</Th>
          <Th numeric>{t("field.completion")}</Th>
          <Th>{t("field.end_date")}</Th>
          <Th>{t("field.status")}</Th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map((row) => (
          <Tr key={row.no}>
            <Td className="font-medium">{row.no}</Td>
            <Td>{row.party}</Td>
            <Td>{t(row.unit)}</Td>
            <Td numeric>
              <MoneyText value={row.amount} />
            </Td>
            <Td numeric>
              <PercentText value={row.completion} />
            </Td>
            <Td>
              <DateText value={row.end} />
            </Td>
            <Td>
              <StatusBadge status={row.status} />
            </Td>
          </Tr>
        ))}
      </tbody>
    </Table>
  );
}

type Row = (typeof ROWS)[number];

/** 36 fictional rows, served in pages of 12 to exercise cursor loading. */
const MANY: Row[] = Array.from({ length: 36 }, (_, i) => {
  const base = ROWS[i % ROWS.length]!;
  const n = String(i + 1).padStart(4, "0");
  return { ...base, no: `SOZ-2026-${n}`, party: `Örnek Taşeron ${(i % 9) + 1}`, amount: base.amount && `${(i + 1) * 137500}.25` };
});
const PAGE = 12;

function SampleDataTable() {
  const { t } = useI18n();
  const [state, setState] = useState(emptyViewState);
  const [loaded, setLoaded] = useState(PAGE);
  const [opened, setOpened] = useState<string | null>(null);
  const column = createColumnHelper<Row>();
  const columns = useMemo(
    () => [
      column.accessor("no", { header: t("field.contract_no"), meta: { label: t("field.contract_no") } }),
      column.accessor("party", { header: t("field.party"), meta: { label: t("field.party") } }),
      column.accessor("unit", { header: t("field.unit"), meta: { label: t("field.unit") }, cell: (c) => t(c.getValue()) }),
      column.accessor("amount", {
        header: t("field.amount"),
        meta: { label: t("field.amount"), numeric: true, decimal: true },
        cell: (c) => <MoneyText value={c.getValue()} />,
      }),
      column.accessor("end", { header: t("field.end_date"), meta: { label: t("field.end_date") }, cell: (c) => <DateText value={c.getValue()} /> }),
      column.accessor("status", { header: t("field.status"), meta: { label: t("field.status") }, cell: (c) => <StatusBadge status={c.getValue()} /> }),
    ],
    [column, t],
  );
  return (
    <div className="space-y-2">
      <DataTable
        label={t("showcase.datatable")}
        columns={columns}
        data={MANY.slice(0, loaded)}
        getRowId={(r) => r.no}
        state={state}
        onStateChange={setState}
        hasMore={loaded < MANY.length}
        onLoadMore={() => setLoaded((n) => Math.min(n + PAGE, MANY.length))}
        onRowOpen={(r) => setOpened(r.no)}
      />
      {opened && <p className="text-sm text-fg-muted">{t("showcase.datatable.opened", { no: opened })}</p>}
    </div>
  );
}

const REMAINING = "4000000.00"; // fictional remaining contract amount

const claimSchema = z
  .object({
    number: z.string(),
    unit: z.string(),
    period_end: z.string().min(1, "form.required"),
    gross: z.string().min(1, "form.required"),
    note: z.string().max(200, "form.too_long"),
  })
  .superRefine((v, ctx) => {
    if (v.gross && compareDecimal(v.gross, REMAINING) > 0) {
      ctx.addIssue({ code: "custom", path: ["gross"], message: "field.gross.error" });
    }
  });

function SampleForm() {
  const { t, tx } = useI18n();
  const notify = useToast();
  const [locked, setLocked] = useState(false);
  const form = useForm(
    claimSchema,
    { number: "SOZ-2026-0002", unit: "ins", period_end: "2026-11-30", gross: "1250000.00", note: "" },
    { readOnly: locked, codeFields: { duplicate_number: "number" } },
  );
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  return (
    <form
      className="grid gap-4 sm:grid-cols-2"
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        if (form.readOnly || !form.validate()) return;
        form.succeeded();
        notify({
          title: t("showcase.toast.saved"),
          tone: "success",
          action: { label: t("showcase.toast.undo"), onClick: () => undefined },
        });
      }}
    >
      {form.readOnly && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted sm:col-span-2">{t("form.readonly")}</p>}
      <Field label={t("field.contract_no")} error={err("number")}>
        {(p) => <Input {...p} value={form.values.number} disabled={form.readOnly} onChange={(e) => form.set("number", e.target.value)} />}
      </Field>
      <Field label={t("field.unit")}>
        {(p) => (
          <Select
            {...p}
            value={form.values.unit}
            disabled={form.readOnly}
            onValueChange={(v) => form.set("unit", v)}
            options={[
              { value: "ins", label: t("unit.ins") },
              { value: "mek", label: t("unit.mek") },
              { value: "elk", label: t("unit.elk") },
            ]}
          />
        )}
      </Field>
      <Field label={t("field.period_end")} error={err("period_end")}>
        {(p) => <DateInput {...p} value={form.values.period_end} disabled={form.readOnly} onValueChange={(v, ok) => form.set("period_end", v, ok)} />}
      </Field>
      <Field label={t("field.gross")} hint={t("field.amount.hint")} error={err("gross")}>
        {(p) => <MoneyInput {...p} value={form.values.gross} disabled={form.readOnly} onValueChange={(v, ok) => form.set("gross", v, ok)} />}
      </Field>
      <Field label={t("field.amount")}>{(p) => <MoneyInput {...p} value={REMAINING} disabled onValueChange={() => undefined} />}</Field>
      <Field label={t("field.note")} optional={t("common.optional")} error={err("note")}>
        {(p) => <Textarea {...p} rows={2} value={form.values.note} disabled={form.readOnly} onChange={(e) => form.set("note", e.target.value)} />}
      </Field>
      {form.formError && (
        <p role="alert" className="text-sm text-danger sm:col-span-2">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} disabled={form.readOnly}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="secondary" onClick={() => form.applyError(new ApiError(409, "duplicate_number"))}>
          {t("showcase.form.server_error")}
        </Button>
        <label className="ml-auto flex items-center gap-2 text-sm text-fg">
          <input type="checkbox" checked={locked} onChange={(e) => setLocked(e.target.checked)} />
          {t("showcase.form.locked")}
        </label>
      </div>
    </form>
  );
}

const SAMPLE_DOC: HeaderDocument = {
  number: null,
  status: "draft",
  amount: "1250000.00",
  steps: [],
  actions: ["edit", "submit", "cancel"],
};

/** Local state machine standing in for the server, to show every header state. */
function SampleDocumentHeader() {
  const { t } = useI18n();
  const [doc, setDoc] = useState<HeaderDocument>(SAMPLE_DOC);
  const now = "2026-12-09T09:30:00Z";
  function act(action: DocumentAction, text?: string) {
    setDoc((d) => {
      switch (action) {
        case "submit":
          return { ...d, status: "pending", status_note: null, steps: [{ sequence: 1, status: "pending" }, { sequence: 2, status: "pending" }], actions: ["approve", "return"] };
        case "approve": {
          const steps = d.steps.map((s, i) => (i === d.steps.findIndex((x) => x.status === "pending") ? { ...s, status: "approved", decided_at: now } : s));
          const done = steps.every((s) => s.status === "approved");
          return done
            ? { ...d, steps, status: "approved", number: "HAK-2026-0007", actions: ["correct", "cancel"] }
            : { ...d, steps };
        }
        case "return":
          return { ...d, status: "draft", status_note: text, steps: [], actions: SAMPLE_DOC.actions };
        case "cancel":
          return { ...d, status: "cancelled", status_note: text, actions: ["correct"] };
        case "correct":
          return SAMPLE_DOC;
        default:
          return d;
      }
    });
  }
  return <DocumentHeaderView title={t("showcase.doc.title")} document={doc} onAction={act} headingLevel={2} />;
}

/** Fictional plan for the Gantt sample. */
const GANTT_ROWS: GanttRow[] = [
  { id: "a", code: "A10", name: "Örnek kazı", start: "2027-01-04", finish: "2027-01-12", baselineStart: "2027-01-04", baselineFinish: "2027-01-11", actualStart: "2027-01-04", actualFinish: "2027-01-12", critical: true },
  { id: "b", code: "A20", name: "Örnek temel betonu", start: "2027-01-13", finish: "2027-01-22", baselineStart: "2027-01-12", baselineFinish: "2027-01-21", actualStart: "2027-01-13", critical: true },
  { id: "c", code: "A30", name: "Örnek tesisat altyapısı", start: "2027-01-14", finish: "2027-01-19", level: 1 },
  { id: "d", code: "A40", name: "Örnek bodrum perdeleri", start: "2027-01-25", finish: "2027-02-03", critical: true },
  { id: "m", code: "M1", name: "Örnek temel bitti", start: "2027-02-03", finish: "2027-02-03", milestone: true, critical: true },
];
const GANTT_LINKS: GanttLink[] = [
  { id: "1", from: "a", to: "b", kind: "FS" },
  { id: "2", from: "b", to: "c", kind: "SS" },
  { id: "3", from: "b", to: "d", kind: "FS" },
  { id: "4", from: "d", to: "m", kind: "FS" },
];

function SampleGantt() {
  const { t, locale } = useI18n();
  const [scale, setScale] = useState<GanttScale>("day");
  const [selected, setSelected] = useState<string | null>(null);
  const toast = useToast();
  return (
    <Gantt
      label={t("showcase.gantt")}
      rows={GANTT_ROWS}
      links={GANTT_LINKS}
      scale={scale}
      onScaleChange={setScale}
      today="2027-01-18"
      selectedId={selected}
      onSelect={setSelected}
      onMove={(id, start) => toast({ title: `${GANTT_ROWS.find((r) => r.id === id)?.code ?? id} → ${formatDate(start, locale)}`, tone: "neutral" })}
    />
  );
}

export function Showcase() {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-6xl space-y-8 p-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
        <div>
          <p className="text-sm font-semibold text-brand">{t("app.name")}</p>
          <h1 className="text-2xl font-semibold text-fg">{t("showcase.title")}</h1>
          <p className="text-sm text-fg-muted">{t("showcase.subtitle")}</p>
        </div>
        <Toolbar />
      </header>

      <Section title={t("showcase.colors")}>
        <Swatches />
      </Section>

      <Section title={t("showcase.typography")}>
        <div className="space-y-1">
          <p className="text-2xl font-semibold text-fg">{t("showcase.heading.1")}</p>
          <p className="text-lg font-semibold text-fg">{t("showcase.heading.2")}</p>
          <p className="text-sm text-fg">{t("showcase.body")}</p>
          <p className="text-xs text-fg-muted">{t("showcase.caption")}</p>
          <p className="text-lg font-semibold text-fg">
            <MoneyText value="141829452.00" />
          </p>
        </div>
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title={t("showcase.buttons")}>
          <div className="flex flex-wrap gap-2">
            <Button icon={<Plus className="size-4" aria-hidden />}>{t("showcase.empty.action")}</Button>
            <Button variant="secondary">{t("common.cancel")}</Button>
            <Button variant="ghost">{t("common.search")}</Button>
            <Button variant="danger">{t("common.reject")}</Button>
            <Button loading>{t("common.save")}</Button>
            <Button size="sm" variant="secondary">
              {t("common.approve")}
            </Button>
          </div>
        </Section>
        <Section title={t("showcase.badges")}>
          <div className="flex flex-wrap gap-2">
            {(["draft", "pending", "approved", "cancelled"] as const).map((s) => (
              <StatusBadge key={s} status={s} />
            ))}
            <Badge tone="brand">HKD-2026-0014</Badge>
            <Tooltip content={t("showcase.tooltip")}>
              <button type="button" className="text-fg-muted" aria-label={t("showcase.tooltip")}>
                <Info className="size-4" aria-hidden />
              </button>
            </Tooltip>
          </div>
        </Section>
      </div>

      <Section title={t("showcase.list")}>
        <SampleList />
      </Section>

      <Section title={t("showcase.datatable")}>
        <SampleDataTable />
      </Section>

      <Section title={t("showcase.doc")}>
        <Card>
          <SampleDocumentHeader />
        </Card>
      </Section>

      <Section title={t("showcase.gantt")}>
        <SampleGantt />
      </Section>

      <Section title={t("showcase.media")}>
        <Card actions={<FileButton size="sm" variant="secondary" accept="image/*" multiple onFiles={() => {}}>{t("showcase.media.pick")}</FileButton>}>
          <ImageGrid
            label={t("showcase.media")}
            items={["1", "2", "3", "4"].map((id) => ({ id, alt: `${t("showcase.media")} ${id}`, caption: `12.12.2026 · B${id}` }))}
          />
        </Card>
      </Section>

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <Card title={t("showcase.form")}>
          <SampleForm />
        </Card>
        <Card title={t("showcase.feedback")}>
          <Tabs
            tabs={[
              {
                value: "summary",
                label: t("showcase.tabs.summary"),
                content: (
                  <div className="space-y-2">
                    <Skeleton className="h-4 w-3/4" />
                    <Skeleton className="h-4 w-1/2" />
                    <Skeleton className="h-16 w-full" />
                  </div>
                ),
              },
              {
                value: "claims",
                label: t("showcase.tabs.claims"),
                content: (
                  <EmptyState
                    icon={<FileText className="size-8" aria-hidden />}
                    title={t("showcase.empty.title")}
                    body={t("showcase.empty.body")}
                    action={<Button size="sm">{t("showcase.empty.action")}</Button>}
                  />
                ),
              },
              {
                value: "files",
                label: t("showcase.tabs.files"),
                content: (
                  <Dialog
                    trigger={<Button variant="danger">{t("common.reject")}</Button>}
                    title={t("showcase.dialog.title")}
                    description={t("showcase.dialog.body")}
                    footer={
                      <>
                        <DialogClose asChild>
                          <Button variant="secondary">{t("common.cancel")}</Button>
                        </DialogClose>
                        <Button variant="danger">{t("common.reject")}</Button>
                      </>
                    }
                  >
                    <Field label={t("showcase.dialog.reason")}>{(p) => <Textarea {...p} />}</Field>
                  </Dialog>
                ),
              },
            ]}
          />
        </Card>
      </div>
    </div>
  );
}
