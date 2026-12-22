import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { api, call } from "@/api/client";
import { useLogout } from "@/api/hooks";
import { Button, Field, Input, usePageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { AuthFrame, FormError, codeOf } from "./AuthFrame";

/** Ask for the reset link. The answer is the same whether or not the account exists. */
export function ForgotPassword({ onBack }: { onBack: () => void }) {
  const { t } = useI18n();
  usePageTitle(t("forgot.title"));
  const send = useMutation({ mutationFn: (email: string) => call(api.POST("/api/v1/auth/password/forgot", { body: { email } })) });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    send.mutate(String(new FormData(event.currentTarget).get("email")));
  }
  return (
    <AuthFrame title={t("forgot.title")}>
      {send.isSuccess ? (
        <p role="status" className="text-sm text-fg">
          {t("forgot.sent")}
        </p>
      ) : (
        <form className="space-y-4" onSubmit={submit}>
          <p className="text-sm text-fg-muted">{t("forgot.body")}</p>
          <Field label={t("login.email")}>{(p) => <Input {...p} name="email" type="email" autoComplete="username" required autoFocus />}</Field>
          <FormError code={codeOf(send.error)} />
          <Button type="submit" className="w-full" loading={send.isPending}>
            {t("forgot.submit")}
          </Button>
        </form>
      )}
      <Button type="button" variant="ghost" size="sm" className="mt-3 w-full" onClick={onBack}>
        {t("forgot.back")}
      </Button>
    </AuthFrame>
  );
}

/** Current (optional) and new password, typed twice; checks what the browser can check. */
export function NewPasswordForm({
  askCurrent,
  submitLabel,
  error,
  loading,
  onSubmit,
}: {
  askCurrent: boolean;
  submitLabel: string;
  error: unknown;
  loading: boolean;
  onSubmit: (current: string, next: string) => void;
}) {
  const { t, tx } = useI18n();
  const [problem, setProblem] = useState<{ field: "next" | "again"; key: string } | null>(null);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next = String(form.get("next"));
    if (next.length < 10) return setProblem({ field: "next", key: "error.weak_password" });
    if (next !== String(form.get("again"))) return setProblem({ field: "again", key: "password.mismatch" });
    setProblem(null);
    onSubmit(String(form.get("current") ?? ""), next);
  }
  const err = (field: string) => (problem?.field === field ? tx(problem.key) : undefined);
  return (
    <form className="space-y-4" onSubmit={submit}>
      {askCurrent && (
        <Field label={t("password.current")}>{(p) => <Input {...p} name="current" type="password" autoComplete="current-password" maxLength={512} required />}</Field>
      )}
      <Field label={t("password.new")} hint={t("password.hint")} error={err("next")}>
        {(p) => <Input {...p} name="next" type="password" autoComplete="new-password" maxLength={512} required />}
      </Field>
      <Field label={t("password.again")} error={err("again")}>
        {(p) => <Input {...p} name="again" type="password" autoComplete="new-password" maxLength={512} required />}
      </Field>
      <FormError code={codeOf(error)} />
      <Button type="submit" className="w-full sm:w-auto" loading={loading}>
        {submitLabel}
      </Button>
    </form>
  );
}

/** A wrong current password answers 401 without the session being over: keep the login form away. */
export const KEEP_SESSION = ["keep-session"];

export function useChangePassword(onDone: () => void) {
  const client = useQueryClient();
  return useMutation({
    mutationKey: KEEP_SESSION,
    mutationFn: (body: { current_password: string; new_password: string }) => call(api.POST("/api/v1/auth/password", { body })),
    onSuccess: async () => {
      onDone();
      await client.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

/** After signing in with a password an administrator gave. */
export function ForcedPasswordChange() {
  const { t } = useI18n();
  usePageTitle(t("password.forced.title"));
  const change = useChangePassword(() => undefined);
  const logout = useLogout();
  return (
    <AuthFrame title={t("password.forced.title")}>
      <p className="mb-4 text-sm text-fg-muted">{t("password.forced.body")}</p>
      <NewPasswordForm askCurrent submitLabel={t("password.save")} error={change.error} loading={change.isPending} onSubmit={(current_password, new_password) => change.mutate({ current_password, new_password })} />
      <Button type="button" variant="ghost" size="sm" className="mt-3 w-full" onClick={() => logout.mutate()}>
        {t("shell.logout")}
      </Button>
    </AuthFrame>
  );
}

/** /reset-password#<token> — opened from the mail. */
export function ResetPassword() {
  const { t } = useI18n();
  usePageTitle(t("reset.title"));
  const [token] = useState(() => window.location.hash.slice(1));
  const reset = useMutation({ mutationFn: (new_password: string) => call(api.POST("/api/v1/auth/password/reset", { body: { token, new_password } })) });
  const home = (
    <Button type="button" className="w-full" onClick={() => window.location.assign("/")}>
      {t("reset.login")}
    </Button>
  );
  return (
    <AuthFrame title={t("reset.title")}>
      {reset.isSuccess ? (
        <div className="space-y-4">
          <p role="status" className="text-sm text-fg">
            {t("reset.done")}
          </p>
          {home}
        </div>
      ) : token ? (
        <NewPasswordForm askCurrent={false} submitLabel={t("password.save")} error={reset.error} loading={reset.isPending} onSubmit={(_, next) => reset.mutate(next)} />
      ) : (
        <div className="space-y-4">
          <FormError code="invalid_reset_token" />
          {home}
        </div>
      )}
    </AuthFrame>
  );
}
