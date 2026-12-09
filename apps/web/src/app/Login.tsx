import { useState, type FormEvent } from "react";

import { ApiError } from "@/api/client";
import { useLogin } from "@/api/hooks";
import { Button, Card, Field, Input } from "@/design";
import { useI18n } from "@/i18n";

export function Login() {
  const { t, tx } = useI18n();
  const login = useLogin();
  const [needsOtp, setNeedsOtp] = useState(false);
  const code = login.error instanceof ApiError ? login.error.code : login.error ? "unexpected" : null;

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
    <main className="flex min-h-full items-center justify-center bg-bg p-4">
      <div className="w-full max-w-sm space-y-4">
        <p className="text-center text-lg font-semibold text-brand">{t("app.name")}</p>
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
        </Card>
      </div>
    </main>
  );
}
