import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Save, Trash2 } from "lucide-react";
import { useRef, useState } from "react";

import { ApiError, api, call } from "@/api/client";
import { useProject } from "@/app/project";
import { Badge, Button, Card, DateInput, DateText, Field, Select, Skeleton, Stat, Table, Td, Textarea, Th, Tr, formatDecimal, todayIso, useToast } from "@/design";
import { useI18n } from "@/i18n";

const SCORES = ["1", "2", "3", "4", "5"];
const errorKey = (e: unknown) => (e instanceof ApiError ? `error.${e.code}` : "error.network");

/** Criterion label from i18n (`supplier.criterion.<code>`); an unknown code shows as is. */
function useCriterion() {
  const { tx } = useI18n();
  return (code: string) => {
    const key = `supplier.criterion.${code}`;
    const label = tx(key);
    return label === key ? code : label;
  };
}

function Score({ value }: { value: string | null }) {
  const { locale } = useI18n();
  return <span className="tabular-nums">{value === null ? "—" : `${formatDecimal(value, locale, 2)} / 5`}</span>;
}

function EvaluationForm({ partyId, criteria, onDone }: { partyId: string; criteria: string[]; onDone: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const { current } = useProject();
  const label = useCriterion();
  const key = useRef(crypto.randomUUID());
  const [on, setOn] = useState(todayIso());
  const [scores, setScores] = useState<Record<string, string>>({});
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/supplier/suppliers/{party_id}/evaluations", {
          params: { path: { party_id: partyId } },
          body: {
            project_id: current?.id ?? "",
            evaluated_on: on,
            scores: Object.fromEntries(criteria.map((c) => [c, Number(scores[c])])),
            note: note.trim() || null,
          },
          headers: { "Idempotency-Key": key.current },
        }),
      ),
    onSuccess: async () => {
      key.current = crypto.randomUUID();
      await client.invalidateQueries({ queryKey: ["supplier", "evaluations", partyId] });
      onDone();
    },
    onError: (e) => setError(errorKey(e)),
  });

  function submit() {
    if (!on || criteria.some((c) => !scores[c])) return setError("supplier.eval.all_scores");
    setError(null);
    save.mutate();
  }

  return (
    <div className="space-y-3 rounded-md border border-border p-4" role="form" aria-label={t("supplier.eval.new")}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label={t("supplier.eval.date")}>{(p) => <DateInput {...p} value={on} onValueChange={(v) => setOn(v)} />}</Field>
        {criteria.map((c) => (
          <Field key={c} label={label(c)}>
            {(p) => (
              <Select
                {...p}
                value={scores[c] || undefined}
                onValueChange={(v) => setScores((prev) => ({ ...prev, [c]: v }))}
                options={SCORES.map((s) => ({ value: s, label: s }))}
              />
            )}
          </Field>
        ))}
        <Field label={t("supplier.eval.note")} optional={t("common.optional")}>
          {(p) => <Textarea {...p} rows={1} value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} />}
        </Field>
      </div>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {tx(error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="button" icon={<Save className="size-4" aria-hidden />} loading={save.isPending} onClick={submit}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </div>
  );
}

/** Company card: performance score (all projects), delivery record and evaluation history. */
export function Evaluations({ partyId }: { partyId: string }) {
  const { t, tx, locale } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const { current, can } = useProject();
  const label = useCriterion();
  const [adding, setAdding] = useState(false);
  const summary = useQuery({
    queryKey: ["supplier", "evaluations", partyId],
    queryFn: () =>
      call(api.GET("/api/v1/supplier/suppliers/{party_id}/evaluations", { params: { path: { party_id: partyId } } })),
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/supplier/evaluations/{evaluation_id}", { params: { path: { evaluation_id: id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["supplier", "evaluations", partyId] }),
    onError: (e) => toast({ tone: "danger", title: tx(errorKey(e)) }),
  });
  const data = summary.data;
  const delivery = data?.delivery;
  return (
    <Card
      title={t("supplier.eval.title")}
      actions={
        current && can("supplier.evaluate") && !adding ? (
          <Button size="sm" variant="ghost" icon={<Plus className="size-4" aria-hidden />} onClick={() => setAdding(true)}>
            {t("supplier.eval.new")}
          </Button>
        ) : undefined
      }
    >
      {!data ? (
        <Skeleton className="h-24 w-full" />
      ) : (
        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label={t("supplier.eval.average")} value={<Score value={data.average} />} />
            {data.criteria.map((c) => (
              <Stat key={c} label={label(c)} value={<Score value={data.by_criterion[c] ?? null} />} />
            ))}
          </dl>
          {delivery && delivery.orders > 0 && (
            <p className="text-sm text-fg">
              {t("supplier.eval.delivery")}: {tx("supplier.eval.delivery_summary", { orders: delivery.orders, late: delivery.late })}
              {delivery.average_delay !== null && (
                <span className="ml-2">
                  <Badge tone="warning">{tx("supplier.eval.average_delay", { days: formatDecimal(delivery.average_delay, locale, 1) })}</Badge>
                </span>
              )}
            </p>
          )}
          {adding && <EvaluationForm partyId={partyId} criteria={data.criteria} onDone={() => setAdding(false)} />}
          {data.items.length === 0 ? (
            <p className="text-sm text-fg-muted">{t("supplier.eval.empty")}</p>
          ) : (
            <Table aria-label={t("supplier.eval.title")}>
              <thead>
                <tr>
                  <Th>{t("supplier.eval.date")}</Th>
                  <Th>{t("supplier.eval.evaluator")}</Th>
                  {data.criteria.map((c) => (
                    <Th key={c} numeric>
                      {label(c)}
                    </Th>
                  ))}
                  <Th numeric>{t("supplier.eval.average")}</Th>
                  <Th>{t("supplier.eval.note")}</Th>
                  <Th>
                    <span className="sr-only">{t("common.delete")}</span>
                  </Th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((e) => (
                  <Tr key={e.id}>
                    <Td>
                      <DateText value={e.evaluated_on} />
                    </Td>
                    <Td>{e.evaluator_name ?? "—"}</Td>
                    {data.criteria.map((c) => (
                      <Td key={c} numeric>
                        {e.scores[c] ?? "—"}
                      </Td>
                    ))}
                    <Td numeric>
                      <Score value={e.average} />
                    </Td>
                    <Td>{e.note ?? "—"}</Td>
                    <Td>
                      {can("supplier.evaluate") && (
                        <Button
                          size="sm"
                          variant="ghost"
                          aria-label={`${t("common.delete")} — ${e.evaluated_on}`}
                          icon={<Trash2 className="size-4" aria-hidden />}
                          onClick={() => remove.mutate(e.id)}
                        />
                      )}
                    </Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
          )}
        </div>
      )}
    </Card>
  );
}
