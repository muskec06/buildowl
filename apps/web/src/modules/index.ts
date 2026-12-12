import { lazy, type ComponentType, type LazyExoticComponent } from "react";

import type { WidgetProps } from "@/app/dashboard/types";
import type { SectionProps } from "@/app/slots";

/**
 * Web screens per module name (the manifest's module); the shell mounts them under the
 * menu path. A module without an entry shows the "under construction" page.
 */
export const MODULE_SCREENS: Record<string, LazyExoticComponent<ComponentType>> = {
  contract: lazy(() => import("./contract/routes")),
  cost: lazy(() => import("./cost/routes")),
  finance: lazy(() => import("./finance/routes")),
  procurement: lazy(() => import("./procurement/routes")),
  site: lazy(() => import("./site/routes")),
  schedule: lazy(() => import("./schedule/routes")),
  supplier: lazy(() => import("./supplier/routes")),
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
  "cost.summary": lazy(() => import("./cost/widgets").then((m) => ({ default: m.CostSummary }))),
  "site.progress": lazy(() => import("./site/widgets").then((m) => ({ default: m.SiteProgress }))),
  "schedule.curve": lazy(() => import("./schedule/widgets").then((m) => ({ default: m.ScheduleCurve }))),
  "procurement.open_orders": lazy(() => import("./procurement/widgets").then((m) => ({ default: m.OpenOrders }))),
};

/**
 * Sections a module adds to another module's screen, per slot name (e.g. "contract.detail").
 * Shown only when the user holds `permission` (a disabled module grants none), so the host
 * screen never imports the guest module.
 */
export const MODULE_SECTIONS: Record<
  string,
  { key: string; permission: string; component: LazyExoticComponent<ComponentType<SectionProps>> }[]
> = {
  "contract.detail": [
    {
      key: "finance.payments",
      permission: "finance.read",
      component: lazy(() => import("./finance/sections").then((m) => ({ default: m.ContractPayments }))),
    },
  ],
  "supplier.detail": [
    {
      key: "procurement.orders",
      permission: "procurement.read",
      component: lazy(() => import("./procurement/sections").then((m) => ({ default: m.SupplierOrders }))),
    },
  ],
};
