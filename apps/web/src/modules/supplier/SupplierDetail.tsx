import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { Attachments } from "@/app/files/Attachments";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { Slot } from "@/app/slots";
import { Badge, Button, Card, DateInput, DateText, EmptyState, Field, Input, Select, Skeleton, Table, Td, Textarea, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

import { Evaluations } from "./Evaluations";
import { useSupplier } from "./SupplierForm";
import { DOCUMENT_KINDS, PARTY_ROLES, ValidityBadge, type DocumentKind, type PartyRole } from "./parts";

type Contact = Schemas["ContactOut"];
type Doc = Schemas["SupplierDocumentOut"];

const orNull = (v: string) => v.trim() || null;

/* --- contacts ------------------------------------------------------------------------- */

const contactSchema = z.object({
  name: z.string().trim().min(1, "form.required").max(200, "form.too_long"),
  title: z.string().max(120, "form.too_long"),
  phone: z.string().max(50, "form.too_long"),
  email: z.union([z.literal(""), z.string().trim().email("form.invalid").max(320, "form.too_long")]),
});

function ContactForm({ partyId, contact, onDone }: { partyId: string; contact?: Contact; onDone: () => void }) {
  const { t, tx } = useI18n();
  const form = useForm(contactSchema, {
    name: contact?.name ?? "", title: contact?.title ?? "", phone: contact?.phone ?? "", email: contact?.email ?? "",
  });
  const [saving, setSaving] = useState(false);
  const err = (n: keyof z.input<typeof contactSchema>) => (form.errors[n] ? tx(form.errors[n]) : undefined);

  async function save() {
    const v = form.validate();
    if (!v) return;
    const body = { name: v.name.trim(), title: orNull(v.title), phone: orNull(v.phone), email: orNull(v.email), note: contact?.note ?? null };
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      if (contact) {
        await call(api.PUT("/api/v1/supplier/contacts/{contact_id}", { params: { path: { contact_id: contact.id } }, body, headers }));
      } else {
        await call(api.POST("/api/v1/supplier/suppliers/{party_id}/contacts", { params: { path: { party_id: partyId } }, body, headers }));
      }
      form.succeeded();
      onDone();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const text = (n: keyof z.input<typeof contactSchema>, label: string, optional = true) => (
    <Field label={label} error={err(n)} optional={optional ? t("common.optional") : undefined}>
      {(p) => <Input {...p} value={form.values[n]} onChange={(e) => form.set(n, e.target.value)} />}
    </Field>
  );
  return (
    <form
      noValidate
      aria-label={t("supplier.contact.add")}
      className="grid gap-3 rounded-md border border-border p-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      {text("name", t("supplier.contact.name"), false)}
      {text("title", t("supplier.contact.title"))}
      {text("phone", t("supplier.field.phone"))}
      {text("email", t("supplier.field.email"))}
      {form.formError && (
        <p role="alert" className="text-sm text-danger sm:col-span-2">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2 sm:col-span-2">
        <Button type="submit" size="sm" loading={saving}>
          {t("common.save")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Contacts({ partyId, contacts, canWrite, refresh }: { partyId: string; contacts: Contact[]; canWrite: boolean; refresh: () => void }) {
  const { t, tx } = useI18n();
  const [editing, setEditing] = useState<string | "new" | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => call(api.DELETE("/api/v1/supplier/contacts/{contact_id}", { params: { path: { contact_id: id } } })),
    onSuccess: refresh,
  });
  const done = () => {
    setEditing(null);
    refresh();
  };
  return (
    <Card
      title={t("supplier.contacts")}
      actions={
        canWrite && editing === null ? (
          <Button size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t("supplier.contact.add")}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {editing === "new" && <ContactForm partyId={partyId} onDone={done} />}
        {contacts.length === 0 && editing !== "new" ? (
          <p className="text-sm text-fg-muted">{t("supplier.contacts.empty")}</p>
        ) : (
          contacts.length > 0 && (
            <Table aria-label={t("supplier.contacts")}>
              <thead>
                <tr>
                  <Th>{t("supplier.contact.name")}</Th>
                  <Th>{t("supplier.contact.title")}</Th>
                  <Th>{t("supplier.field.phone")}</Th>
                  <Th>{t("supplier.field.email")}</Th>
                  {canWrite && (
                    <Th>
                      <span className="sr-only">{t("common.edit")}</span>
                    </Th>
                  )}
                </tr>
              </thead>
              <tbody>
                {contacts.map((c) =>
                  editing === c.id ? (
                    <tr key={c.id}>
                      <td colSpan={5} className="p-2">
                        <ContactForm partyId={partyId} contact={c} onDone={done} />
                      </td>
                    </tr>
                  ) : (
                    <Tr key={c.id}>
                      <Td>{c.name}</Td>
                      <Td>{c.title ?? "—"}</Td>
                      <Td>{c.phone ?? "—"}</Td>
                      <Td>{c.email ? <a className="text-brand hover:underline" href={`mailto:${c.email}`}>{c.email}</a> : "—"}</Td>
                      {canWrite && (
                        <Td>
                          <span className="flex justify-end gap-1">
                            <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${c.name}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(c.id)} />
                            <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${c.name}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => remove.mutate(c.id)} />
                          </span>
                        </Td>
                      )}
                    </Tr>
                  ),
                )}
              </tbody>
            </Table>
          )
        )}
        {remove.error && (
          <p role="alert" className="text-sm text-danger">
            {tx(`error.${remove.error instanceof ApiError ? remove.error.code : "network"}`)}
          </p>
        )}
      </div>
    </Card>
  );
}

/* --- documents ------------------------------------------------------------------------ */

const docSchema = z.object({
  kind: z.string().min(1, "form.required"),
  reference: z.string().max(64, "form.too_long"),
  issued_on: z.string(),
  valid_until: z.string(),
  note: z.string().max(2000, "form.too_long"),
});

function DocumentForm({ partyId, doc, onDone }: { partyId: string; doc?: Doc; onDone: () => void }) {
  const { t, tx } = useI18n();
  const form = useForm(
    docSchema,
    { kind: doc?.kind ?? "", reference: doc?.reference ?? "", issued_on: doc?.issued_on ?? "", valid_until: doc?.valid_until ?? "", note: doc?.note ?? "" },
    { codeFields: { document_dates: "valid_until" } },
  );
  const [saving, setSaving] = useState(false);
  const err = (n: keyof z.input<typeof docSchema>) => (form.errors[n] ? tx(form.errors[n]) : undefined);

  async function save() {
    const v = form.validate();
    if (!v) return;
    const body: Schemas["SupplierDocumentIn"] = {
      kind: v.kind as DocumentKind,
      reference: orNull(v.reference),
      issued_on: v.issued_on || null,
      valid_until: v.valid_until || null,
      note: orNull(v.note),
    };
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      if (doc) {
        await call(api.PUT("/api/v1/supplier/documents/{document_id}", { params: { path: { document_id: doc.id } }, body, headers }));
      } else {
        await call(api.POST("/api/v1/supplier/suppliers/{party_id}/documents", { params: { path: { party_id: partyId } }, body, headers }));
      }
      form.succeeded();
      onDone();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form
      noValidate
      aria-label={t("supplier.document.add")}
      className="grid gap-3 rounded-md border border-border p-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <Field label={t("supplier.document.kind")} error={err("kind")}>
        {(p) => (
          <Select
            {...p}
            value={form.values.kind || undefined}
            onValueChange={(v) => form.set("kind", v)}
            options={DOCUMENT_KINDS.map((k) => ({ value: k, label: t(`supplier.document.kind.${k}`) }))}
          />
        )}
      </Field>
      <Field label={t("supplier.document.reference")} error={err("reference")} optional={t("common.optional")}>
        {(p) => <Input {...p} value={form.values.reference} maxLength={64} onChange={(e) => form.set("reference", e.target.value)} />}
      </Field>
      <Field label={t("supplier.document.issued_on")} error={err("issued_on")} optional={t("common.optional")}>
        {(p) => <DateInput {...p} value={form.values.issued_on} onValueChange={(v, ok) => form.set("issued_on", v, ok)} />}
      </Field>
      <Field label={t("supplier.document.valid_until")} error={err("valid_until")} optional={t("common.optional")}>
        {(p) => <DateInput {...p} value={form.values.valid_until} onValueChange={(v, ok) => form.set("valid_until", v, ok)} />}
      </Field>
      <Field label={t("supplier.field.note")} error={err("note")} optional={t("common.optional")}>
        {(p) => <Textarea {...p} rows={1} value={form.values.note} onChange={(e) => form.set("note", e.target.value)} />}
      </Field>
      {form.formError && (
        <p role="alert" className="text-sm text-danger sm:col-span-2">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2 sm:col-span-2">
        <Button type="submit" size="sm" loading={saving}>
          {t("common.save")}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Documents({ partyId, documents, canWrite, refresh }: { partyId: string; documents: Doc[]; canWrite: boolean; refresh: () => void }) {
  const { t, tx } = useI18n();
  const [editing, setEditing] = useState<string | "new" | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => call(api.DELETE("/api/v1/supplier/documents/{document_id}", { params: { path: { document_id: id } } })),
    onSuccess: refresh,
  });
  const done = () => {
    setEditing(null);
    refresh();
  };
  return (
    <Card
      title={t("supplier.documents")}
      actions={
        canWrite && editing === null ? (
          <Button size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t("supplier.document.add")}
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {editing === "new" && <DocumentForm partyId={partyId} onDone={done} />}
        {documents.length === 0 && editing !== "new" && <p className="text-sm text-fg-muted">{t("supplier.documents.empty")}</p>}
        {remove.error && (
          <p role="alert" className="text-sm text-danger">
            {tx(`error.${remove.error instanceof ApiError ? remove.error.code : "network"}`)}
          </p>
        )}
        <ul className="space-y-3">
          {documents.map((d) => {
            const name = t(`supplier.document.kind.${d.kind}`);
            return editing === d.id ? (
              <li key={d.id}>
                <DocumentForm partyId={partyId} doc={d} onDone={done} />
              </li>
            ) : (
              <li key={d.id} aria-label={name} className="space-y-2 rounded-md border border-border p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-fg">{name}</span>
                    {d.reference && <span className="text-sm text-fg-muted">{d.reference}</span>}
                    <ValidityBadge validity={d.validity} />
                  </div>
                  {canWrite && (
                    <span className="flex gap-1">
                      <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${name}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(d.id)} />
                      <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${name}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => remove.mutate(d.id)} />
                    </span>
                  )}
                </div>
                <dl className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
                  <div>
                    <dt className="text-xs text-fg-muted">{t("supplier.document.issued_on")}</dt>
                    <dd className="text-fg">{d.issued_on ? <DateText value={d.issued_on} /> : "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-fg-muted">{t("supplier.document.valid_until")}</dt>
                    <dd className="text-fg">{d.valid_until ? <DateText value={d.valid_until} /> : "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-fg-muted">{t("supplier.field.note")}</dt>
                    <dd className="text-fg">{d.note ?? "—"}</dd>
                  </div>
                </dl>
                <Attachments
                  target={{ entity: "supplier.document", entity_id: d.id }}
                  canWrite={canWrite}
                  canDelete={canWrite}
                  label={`${t("supplier.document.upload")} — ${name}`}
                />
              </li>
            );
          })}
        </ul>
      </div>
    </Card>
  );
}

/* --- page ----------------------------------------------------------------------------- */

/** /supplier/:id */
export function SupplierDetail() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const navigate = useNavigate();
  const { can, current } = useProject();
  const client = useQueryClient();
  const detail = useSupplier(id);
  const refresh = () => void client.invalidateQueries({ queryKey: ["supplier"] });

  if (detail.error) {
    const missing = detail.error instanceof ApiError && detail.error.status === 404;
    return <EmptyState title={t(missing ? "error.not_found" : "list.error")} />;
  }
  if (!detail.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  const s = detail.data;
  const canWrite = can("supplier.write");
  const field = (label: string, value: ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="text-fg">{value ?? "—"}</dd>
    </div>
  );

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <Link to="/supplier" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("supplier.list.title")}
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold text-fg">{s.name}</h1>
          {s.roles.map((r) => (
            <Badge key={r}>{PARTY_ROLES.includes(r as PartyRole) ? t(`party.role.${r as PartyRole}`) : r}</Badge>
          ))}
        </div>
        {can("core.parties.write") && (
          <Button variant="secondary" icon={<Pencil className="size-4" aria-hidden />} onClick={() => navigate(`/supplier/${id}/edit`)}>
            {t("common.edit")}
          </Button>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {field(t("supplier.field.tax_no"), s.tax_no)}
        {field(t("supplier.field.tax_office"), s.profile.tax_office)}
        {field(t("supplier.field.phone"), s.phone)}
        {field(t("supplier.field.email"), s.email)}
        {field(t("supplier.field.iban"), s.profile.iban)}
        {field(t("supplier.field.payment_terms"), s.profile.payment_terms)}
        {field(t("supplier.field.categories"), s.profile.categories.join(", ") || null)}
        {field(t("supplier.field.address"), s.address)}
      </dl>
      {s.note && <p className="text-sm text-fg">{s.note}</p>}
      <Contacts partyId={s.party_id} contacts={s.contacts} canWrite={canWrite} refresh={refresh} />
      <Documents partyId={s.party_id} documents={s.documents} canWrite={canWrite} refresh={refresh} />
      <Evaluations partyId={s.party_id} />
      {current && <Slot name="supplier.detail" entityId={s.party_id} projectId={current.id} />}
    </div>
  );
}
