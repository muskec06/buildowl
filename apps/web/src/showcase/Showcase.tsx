import { FileText, Info, Moon, Plus, Save, Send, Sun } from "lucide-react";
import { createColumnHelper } from "@tanstack/react-table";
import { useMemo, useState } from "react";

import {
  Badge,
  Button,
  Card,
  DataTable,
  DateText,
  Dialog,
  DialogClose,
  EmptyState,
  Field,
  Input,
  MoneyText,
  PercentText,
  Select,
  Skeleton,
  StatusBadge,
  Table,
  Tabs,
  Td,
  Textarea,
  emptyViewState,
  Th,
  Tooltip,
  Tr,
  palettes,
  useDesign,
  useToast,
} from "@/design";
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

function SampleForm() {
  const { t } = useI18n();
  const notify = useToast();
  const [unit, setUnit] = useState("ins");
  return (
    <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => e.preventDefault()}>
      <Field label={t("field.contract_no")}>{(p) => <Input {...p} defaultValue="SOZ-2026-0002" disabled />}</Field>
      <Field label={t("field.unit")}>
        {(p) => (
          <Select
            {...p}
            value={unit}
            onValueChange={setUnit}
            options={[
              { value: "ins", label: t("unit.ins") },
              { value: "mek", label: t("unit.mek") },
              { value: "elk", label: t("unit.elk") },
            ]}
          />
        )}
      </Field>
      <Field label={t("field.period_end")}>{(p) => <Input {...p} type="date" defaultValue="2026-11-30" />}</Field>
      <Field label={t("field.gross")} hint={t("field.amount.hint")}>
        {(p) => <Input {...p} inputMode="decimal" defaultValue="1.250.000,00" />}
      </Field>
      <Field label={t("field.amount")} error={t("field.gross.error")}>
        {(p) => <Input {...p} inputMode="decimal" defaultValue="4.000.000,00" />}
      </Field>
      <Field label={t("field.note")} optional={t("common.optional")}>
        {(p) => <Textarea {...p} rows={2} />}
      </Field>
      <div className="flex gap-2 sm:col-span-2">
        <Button
          icon={<Save className="size-4" aria-hidden />}
          onClick={() =>
            notify({
              title: t("showcase.toast.saved"),
              tone: "success",
              action: { label: t("showcase.toast.undo"), onClick: () => undefined },
            })
          }
        >
          {t("common.save")}
        </Button>
        <Button variant="secondary" icon={<Send className="size-4" aria-hidden />}>
          {t("common.submit")}
        </Button>
      </div>
    </form>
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
