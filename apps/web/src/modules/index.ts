import { lazy, type ComponentType, type LazyExoticComponent } from "react";

import type { WidgetProps } from "@/app/dashboard/types";

/**
 * Web screens per module name (the manifest's module); the shell mounts them under the
 * menu path. A module without an entry shows the "under construction" page.
 */
export const MODULE_SCREENS: Record<string, LazyExoticComponent<ComponentType>> = {
  contract: lazy(() => import("./contract/routes")),
  finance: lazy(() => import("./finance/routes")),
};

const contractWidget = (name: "Totals" | "Monthly" | "ByUnit" | "Warnings") =>
  lazy(() => import("./contract/widgets").then((m) => ({ default: m[name] })));

/**
 * Dashboard tiles per manifest widget key (shell `widgets`); a key without an entry is
 * skipped. The title is the i18n key `widget.<key>`.
 */
export const MODULE_WIDGETS: Record<string, LazyExoticComponent<ComponentType<WidgetProps>>> = {
  "contract.totals": contractWidget("Totals"),
  "contract.monthly": contractWidget("Monthly"),
  "contract.by_unit": contractWidget("ByUnit"),
  "contract.warnings": contractWidget("Warnings"),
  "finance.cashflow": lazy(() => import("./finance/widgets").then((m) => ({ default: m.CashFlow }))),
};
