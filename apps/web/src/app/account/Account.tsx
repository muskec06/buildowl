import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { useMe, type Me } from "@/api/hooks";
import { FormError, codeOf } from "@/app/AuthFrame";
import { KEEP_SESSION, NewPasswordForm, useChangePassword } from "@/app/PasswordScreens";
import { Badge, Button, Card, Field, Input, PageTitle, QrCode, Select, useToast } from "@/design";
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

/** Two-step verification: enrol an authenticator app, or turn it off. */
function TwoStep({ me }: { me: Me }) {
  const { t } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [disabling, setDisabling] = useState(false);
  const done = async (title: string) => {
    await client.invalidateQueries({ queryKey: ["me"] });
    setup.reset();
    setDisabling(false);
    toast({ tone: "success", title });
  };
  const setup = useMutation({ mutationFn: () => call(api.POST("/api/v1/auth/totp/setup")) });
  const confirm = useMutation({
    mutationFn: (code: string) => call(api.POST("/api/v1/auth/totp/confirm", { body: { code } })),
    onSuccess: () => done(t("account.totp.enabled")),
  });
  const disable = useMutation({
    mutationKey: KEEP_SESSION,
    mutationFn: (body: Schemas["TotpDisableIn"]) => call(api.POST("/api/v1/auth/totp/disable", { body })),
    onSuccess: () => done(t("account.totp.disabled")),
  });
  const read = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    return { code: String(form.get("code")), password: String(form.get("password") ?? "") };
  };
  return (
    <Card title={t("account.totp")} actions={<Badge tone={me.totp_enabled ? "success" : "neutral"}>{t(me.totp_enabled ? "admin.users.totp.on" : "admin.users.totp.off")}</Badge>}>
      <div className="space-y-4">
        <p className="text-sm text-fg-muted">{t("account.totp.body")}</p>
        {me.totp_enabled ? (
          disabling ? (
            <form className="space-y-4" onSubmit={(e) => disable.mutate(read(e))}>
              <Field label={t("password.current")}>{(p) => <Input {...p} name="password" type="password" autoComplete="current-password" required />}</Field>
              <CodeField label={t("login.otp")} hint={t("login.otp.hint")} />
              <FormError code={codeOf(disable.error)} />
              <div className="flex gap-2">
                <Button type="submit" variant="danger" loading={disable.isPending}>
                  {t("account.totp.disable")}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setDisabling(false)}>
                  {t("common.cancel")}
                </Button>
              </div>
            </form>
          ) : (
            <Button variant="secondary" onClick={() => setDisabling(true)}>
              {t("account.totp.disable")}
            </Button>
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
