import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { changedFields } from "@/app/form/diff";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { Button, Card, Checkbox, EmptyState, Field, Input, Skeleton, Textarea, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { PARTY_ROLES, type PartyRole } from "./parts";

type Detail = Schemas["SupplierDetail"];

const schema = z.object({
  name: z.string().trim().min(1, "form.required").max(300, "form.too_long"),
  tax_no: z.string().max(20, "form.too_long"),
  phone: z.string().max(50, "form.too_long"),
  email: z.union([z.literal(""), z.string().trim().email("form.invalid").max(320, "form.too_long")]),
  address: z.string().max(2000, "form.too_long"),
  note: z.string().max(2000, "form.too_long"),
  tax_office: z.string().max(120, "form.too_long"),
  iban: z.string().max(42, "form.too_long"),
  payment_terms: z.string().max(200, "form.too_long"),
  categories: z.string().max(1000, "form.too_long"),
});

type Values = z.input<typeof schema>;
const CARD = ["name", "tax_no", "phone", "email", "address", "note"] as const;

const EMPTY: Values = {
  name: "", tax_no: "", phone: "", email: "", address: "", note: "", tax_office: "", iban: "", payment_terms: "", categories: "",
};

function fromDetail(d: Detail): Values {
  return {
    name: d.name, tax_no: d.tax_no ?? "", phone: d.phone ?? "", email: d.email ?? "", address: d.address ?? "",
    note: d.note ?? "", tax_office: d.profile.tax_office ?? "", iban: d.profile.iban ?? "",
    payment_terms: d.profile.payment_terms ?? "", categories: d.profile.categories.join(", "),
  };
}

const orNull = (v: string) => v.trim() || null;

function cardBody(v: Values): Record<string, string | null> {
  return Object.fromEntries(CARD.map((k) => [k, orNull(v[k])]));
}

function profileBody(v: Values): Schemas["ProfileIn"] {
  return {
    tax_office: orNull(v.tax_office),
    iban: orNull(v.iban),
    payment_terms: orNull(v.payment_terms),
    categories: v.categories.split(",").map((c) => c.trim()).filter(Boolean),
  };
}

function FormBody({ detail }: { detail?: Detail }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const { can } = useProject();
  const initial = detail ? fromDetail(detail) : EMPTY;
  const form = useForm(schema, initial, { codeFields: { duplicate_party_name: "name" } });
  const [roles, setRoles] = useState<PartyRole[]>((detail?.roles ?? []) as PartyRole[]);
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const profileAllowed = can("supplier.write");

  async function save() {
    const v = form.validate();
    if (!v) return;
    // One logical save, two requests: each gets its own key derived from the form's key.
    const key = form.writeKey();
    const headers = { "Idempotency-Key": `${key}:card` };
    setSaving(true);
    let id = detail?.party_id;
    try {
      const card = cardBody(v);
      if (!detail) {
        const created = await call(api.POST("/api/v1/parties", { body: { ...card, name: v.name.trim(), roles } as Schemas["PartyCreate"], headers }));
        id = created.id;
      } else {
        const diff: Record<string, unknown> = changedFields(cardBody(initial), card);
        if ([...roles].sort().join() !== [...detail.roles].sort().join()) diff.roles = roles;
        if (Object.keys(diff).length > 0) {
          await call(api.PATCH("/api/v1/parties/{party_id}", { params: { path: { party_id: detail.party_id } }, body: diff as Schemas["PartyUpdate"], headers }));
        }
      }
      const profile = profileBody(v);
      if (profileAllowed && JSON.stringify(profile) !== JSON.stringify(profileBody(initial))) {
        await call(api.PUT("/api/v1/supplier/suppliers/{party_id}/profile", { params: { path: { party_id: id! } }, body: profile, headers: { "Idempotency-Key": `${key}:profile` } }));
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["supplier"] });
      await client.invalidateQueries({ queryKey: ["reference", "parties"] });
      navigate(`/supplier/${id}`);
    } catch (error) {
      if (!detail && id) {
        // The card exists; only the profile failed: open it so the user can finish there.
        toast({ tone: "danger", title: t("error.unexpected") });
        await client.invalidateQueries({ queryKey: ["supplier"] });
        navigate(`/supplier/${id}/edit`);
        return;
      }
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const text = (name: keyof Values, label: string, opts: { optional?: boolean; hint?: string; disabled?: boolean } = {}) => (
    <Field label={label} error={err(name)} hint={opts.hint} optional={opts.optional === false ? undefined : t("common.optional")}>
      {(p) => <Input {...p} value={form.values[name]} disabled={opts.disabled} onChange={(e) => form.set(name, e.target.value)} />}
    </Field>
  );

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <Card title={t("supplier.form.card")}>
        <div className="grid gap-4 sm:grid-cols-2">
          {text("name", t("supplier.field.name"), { optional: false })}
          {text("tax_no", t("supplier.field.tax_no"))}
          <fieldset className="sm:col-span-2">
            <legend className="mb-1 text-sm font-medium text-fg">{t("supplier.field.roles")}</legend>
            <div className="flex flex-wrap gap-4">
              {PARTY_ROLES.map((r) => (
                <Checkbox
                  key={r}
                  label={t(`party.role.${r}`)}
                  checked={roles.includes(r)}
                  onChange={(e) => setRoles((prev) => (e.target.checked ? [...prev, r] : prev.filter((x) => x !== r)))}
                />
              ))}
            </div>
          </fieldset>
          {text("phone", t("supplier.field.phone"))}
          {text("email", t("supplier.field.email"))}
          <Field label={t("supplier.field.address")} error={err("address")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={2} value={form.values.address} onChange={(e) => form.set("address", e.target.value)} />}
          </Field>
          <Field label={t("supplier.field.note")} error={err("note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={2} value={form.values.note} onChange={(e) => form.set("note", e.target.value)} />}
          </Field>
        </div>
      </Card>
      {profileAllowed && (
        <Card title={t("supplier.form.profile")}>
          <div className="grid gap-4 sm:grid-cols-2">
            {text("tax_office", t("supplier.field.tax_office"))}
            {text("iban", t("supplier.field.iban"))}
            {text("payment_terms", t("supplier.field.payment_terms"))}
            {text("categories", t("supplier.field.categories"), { hint: t("supplier.field.categories.hint") })}
          </div>
        </Card>
      )}
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(detail ? `/supplier/${detail.party_id}` : "/supplier")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-4xl space-y-4 p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("supplier.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

export function useSupplier(id: string) {
  return useQuery({
    queryKey: ["supplier", "detail", id],
    queryFn: () => call(api.GET("/api/v1/supplier/suppliers/{party_id}", { params: { path: { party_id: id } } })),
  });
}

/** /supplier/new */
export function NewSupplier() {
  const { t } = useI18n();
  return (
    <Page title={t("supplier.form.title.create")} back="/supplier">
      <FormBody />
    </Page>
  );
}

/** /supplier/:id/edit */
export function SupplierEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useSupplier(id);
  return (
    <Page title={t("supplier.form.title.edit")} back={`/supplier/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.party_id} detail={detail.data} />
      )}
    </Page>
  );
}
