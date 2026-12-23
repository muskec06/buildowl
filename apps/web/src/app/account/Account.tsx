import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { useMe, type Me } from "@/api/hooks";
import { FormError, codeOf } from "@/app/AuthFrame";
import { KEEP_SESSION, NewPasswordForm, useChangePassword } from "@/app/PasswordScreens";
import { Badge, Button, Card, Dialog, Field, Input, PageTitle, QrCode, Select, useToast } from "@/design";
import { useI18n } from "@/i18n";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
      <span className="text-fg-muted">{label}</span>
      <span className="text-fg">{children}</span>
    </div>
  );
}

function CodeField({ label, hint }: { label: string; hint?: string }) {
  return <Field label={label} hint={hint}>{(p) => <Input {...p} name="code" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required />}</Field>;
}

/** The only time the codes can be read: closed by saying they are kept. */
function RecoveryCodes({ codes, onClose }: { codes: string[]; onClose: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  return (
    <Dialog
      open
      dismissible={false}
      title={t("account.recovery")}
      footer={
        <>
          <Button
            variant="secondary"
            onClick={() => void navigator.clipboard.writeText(codes.join("\n")).then(() => toast({ tone: "success", title: t("account.recovery.copied") }))}
          >
            {t("account.recovery.copy")}
          </Button>
          <Button onClick={onClose}>{t("account.recovery.saved")}</Button>
        </>
      }
    >
      <p className="text-sm text-fg-muted">{t("account.recovery.body")}</p>
      <ul aria-label={t("account.recovery")} className="mt-3 grid gap-x-6 gap-y-1 font-mono text-sm text-fg select-all sm:grid-cols-2">
        {codes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
    </Dialog>
  );
}

const FEW = 3;

/** Two-step verification: enrol an authenticator app, get recovery codes, or turn it off. */
function TwoStep({ me }: { me: Me }) {
  const { t } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [asking, setAsking] = useState<"disable" | "codes" | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const done = async (title: string) => {
    await client.invalidateQueries({ queryKey: ["me"] });
    setup.reset();
    setAsking(null);
    toast({ tone: "success", title });
  };
  const setup = useMutation({ mutationFn: () => call(api.POST("/api/v1/auth/totp/setup")) });
  const confirm = useMutation({
    mutationFn: (code: string) => call(api.POST("/api/v1/auth/totp/confirm", { body: { code } })),
    onSuccess: (made) => {
      setCodes(made.codes);
      return done(t("account.totp.enabled"));
    },
  });
  const disable = useMutation({
    mutationKey: KEEP_SESSION,
    mutationFn: (body: Schemas["SecondFactorIn"]) => call(api.POST("/api/v1/auth/totp/disable", { body })),
    onSuccess: () => done(t("account.totp.disabled")),
  });
  const renew = useMutation({
    mutationKey: KEEP_SESSION,
    mutationFn: (body: Schemas["SecondFactorIn"]) => call(api.POST("/api/v1/auth/totp/recovery-codes", { body })),
    onSuccess: async (made) => {
      setCodes(made.codes);
      setAsking(null);
      await client.invalidateQueries({ queryKey: ["me"] });
    },
  });
  const secured = asking === "codes" ? renew : disable;
  const ask = (what: typeof asking) => {
    disable.reset();
    renew.reset();
    setAsking(what);
  };
  const read = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    return { code: String(form.get("code")), password: String(form.get("password") ?? "") };
  };
  return (
    <Card title={t("account.totp")} actions={<Badge tone={me.totp_enabled ? "success" : "neutral"}>{t(me.totp_enabled ? "admin.users.totp.on" : "admin.users.totp.off")}</Badge>}>
      {codes && <RecoveryCodes codes={codes} onClose={() => setCodes(null)} />}
      <div className="space-y-4">
        <p className="text-sm text-fg-muted">{t("account.totp.body")}</p>
        {me.totp_enabled ? (
          asking ? (
            <form className="space-y-4" onSubmit={(e) => secured.mutate(read(e))}>
              {asking === "codes" && <p className="text-sm text-fg">{t("account.recovery.new.body")}</p>}
              <Field label={t("password.current")}>{(p) => <Input {...p} name="password" type="password" autoComplete="current-password" required />}</Field>
              <Field label={t("account.code_or_recovery")}>
                {(p) => <Input {...p} name="code" autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} maxLength={40} required />}
              </Field>
              <FormError code={codeOf(secured.error)} />
              <div className="flex gap-2">
                <Button type="submit" variant={asking === "codes" ? "primary" : "danger"} loading={secured.isPending}>
                  {t(asking === "codes" ? "account.recovery.new" : "account.totp.disable")}
                </Button>
                <Button type="button" variant="ghost" onClick={() => ask(null)}>
                  {t("common.cancel")}
                </Button>
              </div>
            </form>
          ) : (
            <>
              <p className={me.recovery_codes_left < FEW ? "text-sm text-warning" : "text-sm text-fg"}>
                {t("account.recovery.left", { count: me.recovery_codes_left })}
                {me.recovery_codes_left < FEW && ` — ${t("account.recovery.few")}`}
              </p>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => ask("codes")}>
                  {t("account.recovery.new")}
                </Button>
                <Button variant="secondary" onClick={() => ask("disable")}>
                  {t("account.totp.disable")}
                </Button>
              </div>
            </>
          )
        ) : setup.data ? (
          <form className="space-y-4" onSubmit={(e) => confirm.mutate(read(e).code)}>
            <p className="text-sm text-fg">{t("account.totp.scan")}</p>
            <QrCode value={setup.data.uri} label={t("account.totp.qr")} />
            <p className="text-sm text-fg-muted">
              {t("account.totp.secret")} <code className="font-mono text-fg break-all select-all">{setup.data.secret.replace(/(.{4})(?=.)/g, "$1 ")}</code>
            </p>
            <CodeField label={t("account.totp.code")} />
            <FormError code={codeOf(confirm.error)} />
            <div className="flex gap-2">
              <Button type="submit" loading={confirm.isPending}>
                {t("account.totp.confirm")}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setup.reset()}>
                {t("common.cancel")}
              </Button>
            </div>
          </form>
        ) : (
          <>
            <FormError code={codeOf(setup.error)} />
            <Button variant="secondary" loading={setup.isPending} onClick={() => setup.mutate()}>
              {t("account.totp.enable")}
            </Button>
          </>
        )}
      </div>
    </Card>
  );
}

/** /account — own language, password, two-step verification and sessions. */
export function Account({ me: loaded }: { me: Me }) {
  const { t, locale } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const me = useMe().data ?? loaded;
  const [formKey, setFormKey] = useState(0); // a changed password leaves empty fields behind
  const language = useMutation({
    mutationFn: (next: "tr" | "en") => call(api.PATCH("/api/v1/auth/me", { body: { locale: next } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["me"] }),
    onError: () => toast({ tone: "danger", title: t("error.network") }),
  });
  const password = useChangePassword(() => {
    setFormKey((k) => k + 1);
    toast({ tone: "success", title: t("password.changed") });
  });
  const everywhere = useMutation({
    mutationFn: () => call(api.POST("/api/v1/auth/logout-all")),
    onSuccess: () => client.resetQueries(),
    onError: () => toast({ tone: "danger", title: t("error.network") }),
  });
  return (
    <div className="mx-auto max-w-2xl space-y-4 p-4 sm:p-6">
      <PageTitle>{t("account.title")}</PageTitle>
      <Card>
        <div className="space-y-3">
          <Row label={t("admin.users.name")}>{me.display_name}</Row>
          <Row label={t("admin.users.email")}>{me.email}</Row>
          <Row label={t("account.language")}>
            <span className="block w-40">
              <Select
                aria-label={t("account.language")}
                value={locale}
                onValueChange={(v) => language.mutate(v as "tr" | "en")}
                options={[
                  { value: "tr", label: "Türkçe" },
                  { value: "en", label: "English" },
                ]}
              />
            </span>
          </Row>
          <Row label={t("prefs.title")}>
            <Link to="/settings/notifications" className="font-medium text-brand hover:underline">
              {t("common.edit")}
            </Link>
          </Row>
          <p className="text-xs text-fg-muted">{t("account.identity.hint")}</p>
        </div>
      </Card>
      {me.has_password ? (
        <>
          <Card title={t("account.password")}>
            <NewPasswordForm
              key={formKey}
              askCurrent
              submitLabel={t("password.save")}
              error={password.error}
              loading={password.isPending}
              onSubmit={(current_password, new_password) => password.mutate({ current_password, new_password })}
            />
          </Card>
          <TwoStep me={me} />
        </>
      ) : (
        <Card>
          <p className="text-sm text-fg-muted">{t("account.sso")}</p>
        </Card>
      )}
      <Card title={t("account.sessions")}>
        <p className="mb-3 text-sm text-fg-muted">{t("account.sessions.body")}</p>
        <Button variant="secondary" loading={everywhere.isPending} onClick={() => everywhere.mutate()}>
          {t("account.sessions.end")}
        </Button>
      </Card>
    </div>
  );
}
