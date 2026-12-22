import { useMutation } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { Badge, Button, FileButton, MoneyText, Table, Td, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

type Sheet = Schemas["BudgetSheet"];

/** Amounts per cost code out of an Excel file: what was read is shown first, then taken over. */
export function BudgetImport({ projectId, onApply }: { projectId: string; onApply: (amounts: Record<string, string>) => void }) {
  const { t, tx } = useI18n();
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const read = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return call(
        api.POST("/api/v1/cost/budgets/read-xlsx", {
          params: { query: { project_id: projectId } },
          body: form as never,
          bodySerializer: (b: unknown) => b as FormData,
        }),
      );
    },
    onMutate: () => setSheet(null),
    onSuccess: setSheet,
  });

  const lines = sheet?.rows.filter((r) => r.state === "ok") ?? [];
  const subtotals = sheet?.rows.filter((r) => r.state === "subtotal").length ?? 0;
  const bad = sheet?.rows.filter((r) => r.state !== "ok" && r.state !== "subtotal") ?? [];
  const differs = sheet !== null && sheet.file_total !== null && Number(sheet.file_total) !== Number(sheet.total);

  return (
    <div className="mb-3 space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <FileButton
          variant="secondary"
          size="sm"
          accept=".xlsx"
          icon={<Upload className="size-4" aria-hidden />}
          loading={read.isPending}
          onFiles={(files) => files[0] && read.mutate(files[0])}
        >
          {t("budget.import.pick")}
        </FileButton>
        <span className="text-xs text-fg-muted">{t("budget.import.hint")}</span>
      </div>
      {read.isError && (
        <p role="alert" className="text-sm text-danger">
          {tx(`error.${read.error instanceof ApiError ? read.error.code : "network"}`)}
        </p>
      )}
      {sheet && (
        <section aria-label={t("budget.import.preview")} className="space-y-3 rounded-md border border-border p-3">
          <p className="text-sm">
            {t("budget.import.found", { sheet: sheet.sheet, count: lines.length })} <MoneyText value={sheet.total} />
          </p>
          {subtotals > 0 && <p className="text-sm text-fg-muted">{t("budget.import.subtotals", { count: subtotals })}</p>}
          {differs && (
            <p role="alert" className="text-sm text-danger">
              {t("budget.import.differs")} <MoneyText value={sheet.file_total!} />
            </p>
          )}
          {bad.length > 0 && (
            <Table aria-label={t("budget.import.bad")}>
              <thead>
                <tr>
                  <Th>{t("budget.import.line")}</Th>
                  <Th>{t("request.line.cost_code")}</Th>
                  <Th>{t("budget.import.problem")}</Th>
                </tr>
              </thead>
              <tbody>
                {bad.map((r) => (
                  <Tr key={r.line}>
                    <Td>{r.line}</Td>
                    <Td>{[r.code, r.name].filter(Boolean).join(" ") || "—"}</Td>
                    <Td>
                      <Badge tone="danger">{tx(`budget.import.state.${r.state}`)}</Badge>
                    </Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              disabled={lines.length === 0}
              onClick={() => {
                onApply(Object.fromEntries(lines.map((r) => [r.cost_code_id!, r.amount!])));
                setSheet(null);
              }}
            >
              {t("budget.import.apply")}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSheet(null)}>
              {t("common.cancel")}
            </Button>
          </div>
        </section>
      )}
    </div>
  );
}
