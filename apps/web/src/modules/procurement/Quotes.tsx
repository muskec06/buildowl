import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileCheck, Plus, Save, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { useNavigate } from "react-router";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import {
  Badge,
  Button,
  Card,
  DateInput,
  Field,
  Input,
  MoneyInput,
  MoneyText,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
  Tr,
  todayIso,
  useToast,
} from "@/design";
import { useI18n } from "@/i18n";

import { PriceText, QuantityText, VAT_RATES, vatLabel } from "./parts";

type RequestLine = Schemas["RequestLineOut"];

const newKey = () => crypto.randomUUID();
const errorKey = (e: unknown) => (e instanceof ApiError ? `error.${e.code}` : "error.network");

/** Quote entry for an approved request: firm, dates, a unit price per line (empty = not offered). */
function QuoteForm({ requestId, lines, onDone }: { requestId: string; lines: RequestLine[]; onDone: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const parties = useParties();
  const key = useRef(newKey());
  const [party, setParty] = useState("");
  const [quoteDate, setQuoteDate] = useState(todayIso());
  const [validUntil, setValidUntil] = useState("");
  const [reference, setReference] = useState("");
  const [vat, setVat] = useState<string>("0.20");
  const [prices, setPrices] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/procurement/quotes", {
          body: {
            request_id: requestId,
            party_id: party,
            quote_date: quoteDate,
            valid_until: validUntil || null,
            reference: reference.trim() || null,
            lines: lines
              .filter((l) => prices[l.id])
              .map((l) => ({ request_line_id: l.id, unit_price: prices[l.id]!, vat_rate: vat })),
          },
          headers: { "Idempotency-Key": key.current },
        }),
      ),
    onSuccess: async () => {
      key.current = newKey();
      await client.invalidateQueries({ queryKey: ["procurement", "comparison", requestId] });
      onDone();
    },
    onError: (e) => setError(errorKey(e)),
  });

  function submit() {
    if (!party || !quoteDate) return setError("form.required");
    if (!lines.some((l) => prices[l.id])) return setError("quote.no_price");
    setError(null);
    save.mutate();
  }

  return (
    <div className="space-y-3 rounded-md border border-border p-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Field label={t("quote.field.party")}>
          {(p) => (
            <Select
              {...p}
              value={party || undefined}
              onValueChange={setParty}
              options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
            />
          )}
        </Field>
        <Field label={t("quote.field.quote_date")}>
          {(p) => <DateInput {...p} value={quoteDate} onValueChange={(v) => setQuoteDate(v)} />}
        </Field>
        <Field label={t("quote.field.valid_until")} optional={t("common.optional")}>
          {(p) => <DateInput {...p} value={validUntil} onValueChange={(v) => setValidUntil(v)} />}
        </Field>
        <Field label={t("quote.field.reference")} optional={t("common.optional")}>
          {(p) => <Input {...p} value={reference} maxLength={64} onChange={(e) => setReference(e.target.value)} />}
        </Field>
        <Field label={t("quote.field.vat_rate")}>
          {(p) => (
            <Select {...p} value={vat} onValueChange={setVat} options={VAT_RATES.map((r) => ({ value: r, label: vatLabel(r) }))} />
          )}
        </Field>
      </div>
      <Table>
        <thead>
          <tr>
            <Th>{t("request.line.description")}</Th>
            <Th numeric>{t("request.line.quantity")}</Th>
            <Th numeric>{t("quote.field.unit_price")}</Th>
          </tr>
        </thead>
        <tbody>
          {lines.map((l) => (
            <Tr key={l.id}>
              <Td>{l.description}</Td>
              <Td numeric>
                <QuantityText value={l.quantity} unit={l.unit} />
              </Td>
              <Td numeric>
                <MoneyInput
                  aria-label={`${t("quote.field.unit_price")} — ${l.description}`}
                  value={prices[l.id] ?? ""}
                  places={4}
                  onValueChange={(v) => setPrices((prev) => ({ ...prev, [l.id]: v }))}
                />
              </Td>
            </Tr>
          ))}
        </tbody>
      </Table>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {tx(error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="button" icon={<Save className="size-4" aria-hidden />} loading={save.isPending} onClick={submit}>
          {t("quote.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </div>
  );
}

/** Quotes of an approved request side by side: lowest prices marked, order from a quote. */
export function Quotes({ requestId, lines }: { requestId: string; lines: RequestLine[] }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const { can } = useProject();
  const parties = useParties();
  const [adding, setAdding] = useState(false);
  const orderKey = useRef(newKey());
  const comparison = useQuery({
    queryKey: ["procurement", "comparison", requestId],
    queryFn: () =>
      call(api.GET("/api/v1/procurement/requests/{request_id}/comparison", { params: { path: { request_id: requestId } } })),
  });
  const fail = (e: unknown) => toast({ tone: "danger", title: tx(errorKey(e)) });
  const order = useMutation({
    mutationFn: (quoteId: string) =>
      call(
        api.POST("/api/v1/procurement/orders", {
          body: { quote_id: quoteId, order_date: todayIso() },
          headers: { "Idempotency-Key": `${orderKey.current}:${quoteId}` },
        }),
      ),
    onSuccess: async (created) => {
      orderKey.current = newKey();
      await client.invalidateQueries({ queryKey: ["procurement"] });
      navigate(`/procurement/orders/${created.order.id}`);
    },
    onError: fail,
  });
  const remove = useMutation({
    mutationFn: (quoteId: string) =>
      call(api.DELETE("/api/v1/procurement/quotes/{quote_id}", { params: { path: { quote_id: quoteId } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["procurement", "comparison", requestId] }),
    onError: fail,
  });

  const data = comparison.data;
  const quotes = data?.quotes ?? [];
  return (
    <Card
      title={t("quote.title")}
      actions={
        can("procurement.quote.write") && !adding ? (
          <Button size="sm" variant="ghost" icon={<Plus className="size-4" aria-hidden />} onClick={() => setAdding(true)}>
            {t("quote.new")}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-4">
        {adding && <QuoteForm requestId={requestId} lines={lines} onDone={() => setAdding(false)} />}
        {!data ? (
          <Skeleton className="h-24 w-full" />
        ) : quotes.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("quote.empty")}</p>
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>{t("request.line.description")}</Th>
                <Th numeric>{t("request.line.quantity")}</Th>
                {quotes.map((q) => (
                  <Th key={q.quote_id} numeric>
                    {parties.name(q.party_id) ?? "—"}
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.lines.map((l) => (
                <Tr key={l.request_line_id}>
                  <Td>{l.description}</Td>
                  <Td numeric>
                    <QuantityText value={l.quantity} unit={l.unit} />
                  </Td>
                  {l.offers.map((o, i) => (
                    <Td key={quotes[i]!.quote_id} numeric>
                      {o === null ? (
                        <span className="text-fg-muted">{t("quote.not_offered")}</span>
                      ) : (
                        <div className="space-y-1">
                          <div>
                            <PriceText value={o.unit_price} />
                            {o.cheapest && (
                              <span className="ml-2">
                                <Badge tone="success">{t("quote.lowest")}</Badge>
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-fg-muted">
                            <MoneyText value={o.net} />
                          </div>
                        </div>
                      )}
                    </Td>
                  ))}
                </Tr>
              ))}
              <Tr>
                <Td>{t("quote.total.net")}</Td>
                <Td />
                {quotes.map((q) => (
                  <Td key={q.quote_id} numeric>
                    <MoneyText value={q.net} />
                  </Td>
                ))}
              </Tr>
              <Tr>
                <Td>{t("quote.total.gross")}</Td>
                <Td />
                {quotes.map((q) => (
                  <Td key={q.quote_id} numeric>
                    <div className="space-y-1">
                      <div className="font-semibold">
                        <MoneyText value={q.gross} />
                      </div>
                      {q.cheapest && <Badge tone="success">{t("quote.best")}</Badge>}
                      {!q.complete && <Badge tone="warning">{t("quote.incomplete")}</Badge>}
                    </div>
                  </Td>
                ))}
              </Tr>
              <Tr>
                <Td />
                <Td />
                {quotes.map((q) => {
                  const firm = parties.name(q.party_id) ?? "";
                  return (
                    <Td key={q.quote_id} numeric>
                      <div className="flex justify-end gap-1">
                        {can("procurement.order.write") && (
                          <Button
                            size="sm"
                            icon={<FileCheck className="size-4" aria-hidden />}
                            aria-label={`${t("quote.to_order")} — ${firm}`}
                            loading={order.isPending && order.variables === q.quote_id}
                            onClick={() => order.mutate(q.quote_id)}
                          >
                            {t("quote.to_order")}
                          </Button>
                        )}
                        {can("procurement.quote.write") && (
                          <Button
                            size="sm"
                            variant="ghost"
                            aria-label={`${t("common.delete")} — ${firm}`}
                            icon={<Trash2 className="size-4" aria-hidden />}
                            onClick={() => remove.mutate(q.quote_id)}
                          />
                        )}
                      </div>
                    </Td>
                  );
                })}
              </Tr>
            </tbody>
          </Table>
        )}
      </div>
    </Card>
  );
}
