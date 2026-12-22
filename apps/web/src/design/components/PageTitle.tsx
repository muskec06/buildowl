import { useEffect, useRef, type ReactNode } from "react";

import { useI18n } from "@/i18n";

/** Names the browser tab after the screen ("Hakedişler · BuildOwl"); null leaves it alone. */
export function usePageTitle(title: string | null) {
  const { t } = useI18n();
  const app = t("app.name");
  useEffect(() => {
    if (title === null) return;
    document.title = title ? `${title} · ${app}` : app;
    return () => {
      document.title = app;
    };
  }, [title, app]);
}

/** The heading of a screen; also the title of the browser tab. */
export function PageTitle({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const app = t("app.name");
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${heading.current?.textContent ?? ""} · ${app}`;
    return () => {
      document.title = app;
    };
  }, [children, app]);
  return (
    <h1 ref={heading} className="text-xl font-semibold text-fg">
      {children}
    </h1>
  );
}
