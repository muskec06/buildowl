import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, api, call } from "@/api/client";
import { useLogin } from "@/api/hooks";
import { Button, Field, Input, usePageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { AuthFrame, FormError } from "./AuthFrame";
import { ForgotPassword } from "./PasswordScreens";

export function Login() {
  const { t, tx } = useI18n();
  const login = useLogin();
  usePageTitle(t("login.title"));
  const [needsOtp, setNeedsOtp] = useState(false);
  const [noPhone, setNoPhone] = useState(false);
  const sso = useQuery({ queryKey: ["auth", "oidc"], queryFn: () => call(api.GET("/api/v1/auth/oidc/config")) });
  const config = useQuery({ queryKey: ["auth", "config"], queryFn: () => call(api.GET("/api/v1/auth/config")) });
  const [forgot, setForgot] = useState(false);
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

  if (forgot) return <ForgotPassword onBack={() => setForgot(false)} />;

  return (
    <AuthFrame title={t("login.title")}>
      <form className="space-y-4" onSubmit={submit}>
        <Field label={t("login.email")}>
          {(p) => <Input {...p} name="email" type="email" autoComplete="username" required autoFocus />}
        </Field>
        <Field label={t("login.password")}>
          {(p) => <Input {...p} name="password" type="password" autoComplete="current-password" required />}
        </Field>
        {needsOtp && (
          <div className="space-y-1">
            {noPhone ? (
              <Field label={t("login.recovery")} hint={t("login.recovery.hint")}>
                {(p) => <Input {...p} key="recovery" name="otp" autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={40} required autoFocus />}
              </Field>
            ) : (
              <Field label={t("login.otp")} hint={t("login.otp.hint")}>
                {(p) => <Input {...p} key="app" name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" required />}
              </Field>
            )}
            <Button type="button" variant="ghost" size="sm" onClick={() => setNoPhone(!noPhone)}>
              {t(noPhone ? "login.otp.app" : "login.otp.lost")}
            </Button>
          </div>
        )}
        <FormError code={code === "totp_required" ? null : code} />
        <Button type="submit" className="w-full" loading={login.isPending}>
          {t("login.submit")}
        </Button>
      </form>
      {config.data?.password_reset && (
        <Button type="button" variant="ghost" size="sm" className="mt-3 w-full" onClick={() => setForgot(true)}>
          {t("login.forgot")}
        </Button>
      )}
      {sso.data?.enabled && (
        <div className="mt-4 space-y-3 border-t border-border pt-4">
          <p className="text-center text-xs text-fg-muted">{t("login.or")}</p>
          <Button type="button" variant="secondary" className="w-full" onClick={startSso}>
            {tx("login.sso", { provider: sso.data.label ?? "SSO" })}
          </Button>
        </div>
      )}
    </AuthFrame>
  );
}
