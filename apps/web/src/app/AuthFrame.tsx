import type { ReactNode } from "react";

import { ApiError } from "@/api/client";
import { Card, Logo } from "@/design";
import { useI18n } from "@/i18n";

/** The screen around sign-in, password reset and the forced password change. */
export function AuthFrame({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useI18n();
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
          <Card title={title}>{children}</Card>
        </div>
      </div>
    </main>
  );
}

export function FormError({ code }: { code: string | null | undefined }) {
  const { tx } = useI18n();
  if (!code) return null;
  return (
    <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
      {tx(`error.${code}`)}
    </p>
  );
}

/** Error code of a failed request on the password forms; the e-mail is not asked there. */
export function codeOf(error: unknown): string | null {
  if (!error) return null;
  if (!(error instanceof ApiError)) return "network";
  return error.code === "invalid_credentials" ? "wrong_password" : error.code;
}
