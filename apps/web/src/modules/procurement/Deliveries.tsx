import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PackageCheck, Save } from "lucide-react";
import { useRef, useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { Button, Card, DateInput, DateText, Field, Input, MoneyInput, Skeleton, Table, Td, Th, Tr, compareDecimal, todayIso } from "@/design";
import { useI18n } from "@/i18n";

import { QuantityText } from "./parts";

type OrderLine = Schemas["OrderLineOut"];

const errorKey = (e: unknown) => (e instanceof ApiError ? `error.${e.code}` : "error.network");

/** Goods received for an approved order (quantity per line, never above what is open). */
function DeliveryForm({ orderId, lines, onDone }: { orderId: string; lines: OrderLine[]; onDone: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const key = useRef(crypto.randomUUID());
  const [on, setOn] = useState(todayIso());
  const [waybill, setWaybill] = useState("");
  const [qty, setQty] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const open = lines.filter((l) => compareDecimal(l.open, "0") > 0);
  const save = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/procurement/deliveries", {
          body: {
            order_id: orderId,
            delivered_on: on,
            waybill_no: waybill.trim() || null,
            lines: open.filter((l) => qty[l.id]).map((l) => ({ order_line_id: l.id, quantity: qty[l.id]! })),
          },
          headers: { "Idempotency-Key": key.current },
        }),
      ),
    onSuccess: async () => {
      key.current = crypto.randomUUID();
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      await client.invalidateQueries({ queryKey: ["procurement"] });
      onDone();
    },
    onError: (e) => setError(errorKey(e)),
  });

  function submit() {
    if (!on) return setError("form.required");
    if (!open.some((l) => qty[l.id])) return setError("delivery.no_quantity");
    const over = open.find((l) => qty[l.id] && compareDecimal(qty[l.id]!, l.open) > 0);
    if (over) return setError("error.delivery_exceeds_order");
    setError(null);
    save.mutate();
  }

  return (
    <div className="space-y-3 rounded-md border border-border p-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("delivery.field.delivered_on")}>{(p) => <DateInput {...p} value={on} onValueChange={(v) => setOn(v)} />}</Field>
        <Field label={t("delivery.field.waybill_no")} optional={t("common.optional")}>
          {(p) => <Input {...p} value={waybill} maxLength={64} onChange={(e) => setWaybill(e.target.value)} />}
        </Field>
      </div>
      <Table>
        <thead>
          <tr>
            <Th>{t("request.line.description")}</Th>
            <Th numeric>{t("order.line.open")}</Th>
            <Th numeric>{t("delivery.field.quantity")}</Th>
          </tr>
        </thead>
        <tbody>
          {open.map((l) => (
            <Tr key={l.id}>
              <Td>{l.description}</Td>
              <Td numeric>
                <QuantityText value={l.open} unit={l.unit} />
              </Td>
              <Td numeric>
                <MoneyInput
                  aria-label={`${t("delivery.field.quantity")} — ${l.description}`}
                  value={qty[l.id] ?? ""}
                  places={3}
                  minPlaces={0}
                  currency={null}
                  onValueChange={(v) => setQty((prev) => ({ ...prev, [l.id]: v }))}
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
          {t("delivery.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </div>
  );
}

/** Deliveries of an order; approved orders with open lines take new ones. */
export function Deliveries({ orderId, approved, lines }: { orderId: string; approved: boolean; lines: OrderLine[] }) {
  const { t } = useI18n();
  const { can } = useProject();
  const [adding, setAdding] = useState(false);
  const list = useQuery({
    queryKey: ["procurement", "deliveries", orderId],
    queryFn: () => call(api.GET("/api/v1/procurement/orders/{order_id}/deliveries", { params: { path: { order_id: orderId } } })),
  });
  const byLine = new Map(lines.map((l) => [l.id, l]));
  const anyOpen = lines.some((l) => compareDecimal(l.open, "0") > 0);
  const canAdd = approved && anyOpen && can("procurement.delivery.write") && !adding;
  return (
    <Card
      title={t("delivery.title")}
      actions={
        canAdd ? (
          <Button size="sm" variant="ghost" icon={<PackageCheck className="size-4" aria-hidden />} onClick={() => setAdding(true)}>
            {t("delivery.new")}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-4">
        {adding && <DeliveryForm orderId={orderId} lines={lines} onDone={() => setAdding(false)} />}
        {!approved && <p className="text-sm text-fg-muted">{t("delivery.after_approval")}</p>}
        {list.isPending ? (
          <Skeleton className="h-16 w-full" />
        ) : (list.data ?? []).length === 0 ? (
          approved && <p className="text-sm text-fg-muted">{t("delivery.empty")}</p>
        ) : (
          <Table aria-label={t("delivery.title")}>
            <thead>
              <tr>
                <Th>{t("delivery.field.delivered_on")}</Th>
                <Th>{t("delivery.field.waybill_no")}</Th>
                <Th>{t("request.line.description")}</Th>
                <Th numeric>{t("delivery.field.quantity")}</Th>
              </tr>
            </thead>
            <tbody>
              {(list.data ?? []).flatMap((d) =>
                d.lines.map((x, i) => (
                  <Tr key={`${d.id}:${x.order_line_id}`}>
                    <Td>{i === 0 ? <DateText value={d.delivered_on} /> : ""}</Td>
                    <Td>{i === 0 ? (d.waybill_no ?? "—") : ""}</Td>
                    <Td>{byLine.get(x.order_line_id)?.description ?? "—"}</Td>
                    <Td numeric>
                      <QuantityText value={x.quantity} unit={byLine.get(x.order_line_id)?.unit} />
                    </Td>
                  </Tr>
                )),
              )}
            </tbody>
          </Table>
        )}
      </div>
    </Card>
  );
}
