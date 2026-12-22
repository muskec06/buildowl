import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, api, call } from "@/api/client";
import { useLogin } from "@/api/hooks";
import { Button, Card, Field, Input, Logo, usePageTitle } from "@/design";
import { useI18n } from "@/i18n";

export function Login() {
  const { t, tx } = useI18n();
  const login = useLogin();
  usePageTitle(t("login.title"));
  const [needsOtp, setNeedsOtp] = useState(false);
  const sso = useQuery({ queryKey: ["auth", "oidc"], queryFn: () => call(api.GET("/api/v1/auth/oidc/config")) });
  // A refused single sign-on comes back as ?sso_error=<code> (D-128).
  const [ssoError] = useState(() => new URLSearchParams(window.location.search).get("sso_error"));
  const code = login.error instanceof ApiError ? login.error.code : login.error ? "unexpected" : ssoError;

  function startSso() {
    const params = new URLSearchParams(window.location.search);
    params.delete("sso_error");
    const rest = params.toString();
    const next = `${window.location.pathname}${rest ? `?${rest}` : ""}`;
    window.location.assign(`/api/v1/auth/oidc/start?${new URLSearchParams({ next })}`);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    login.mutate(
      {
        email: String(form.get("email")),
        password: String(form.get("password")),
        otp: needsOtp ? String(form.get("otp") ?? "") : null,
      },
      {
        onError: (error) => {
          if (error instanceof ApiError && error.code === "totp_required") setNeedsOtp(true);
        },
      },
    );
  }

  return (
    <main className="grid min-h-full bg-bg lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-brand p-12 text-brand-fg lg:flex dark:bg-brand-soft dark:text-fg">
        <Logo name={t("app.name")} size="lg" inverted />
        <p className="max-w-md text-3xl leading-snug font-semibold">{t("login.tagline")}</p>
        <p className="text-sm opacity-80">{t("login.scope")}</p>
      </div>
      <div className="flex items-center justify-center p-4">
        <div className="w-full max-w-sm space-y-6">
          <div className="flex justify-center lg:hidden">
            <Logo name={t("app.name")} size="lg" />
          </div>
          <Card title={t("login.title")}>
            <form className="space-y-4" onSubmit={submit}>
              <Field label={t("login.email")}>
                {(p) => <Input {...p} name="email" type="email" autoComplete="username" required autoFocus />}
              </Field>
              <Field label={t("login.password")}>
                {(p) => <Input {...p} name="password" type="password" autoComplete="current-password" required />}
              </Field>
              {needsOtp && (
                <Field label={t("login.otp")} hint={t("login.otp.hint")}>
                  {(p) => (
                    <Input {...p} name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" required />
                  )}
                </Field>
              )}
              {code && code !== "totp_required" && (
                <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
                  {tx(`error.${code}`)}
                </p>
              )}
              <Button type="submit" className="w-full" loading={login.isPending}>
                {t("login.submit")}
              </Button>
            </form>
            {sso.data?.enabled && (
              <div className="mt-4 space-y-3 border-t border-border pt-4">
                <p className="text-center text-xs text-fg-muted">{t("login.or")}</p>
                <Button type="button" variant="secondary" className="w-full" onClick={startSso}>
                  {tx("login.sso", { provider: sso.data.label ?? "SSO" })}
                </Button>
              </div>
            )}
          </Card>
        </div>
      </div>
    </main>
  );
}
