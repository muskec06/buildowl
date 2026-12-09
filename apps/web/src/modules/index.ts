import { lazy, type ComponentType, type LazyExoticComponent } from "react";

/**
 * Web screens per module name (the manifest's module); the shell mounts them under the
 * menu path. A module without an entry shows the "under construction" page.
 */
export const MODULE_SCREENS: Record<string, LazyExoticComponent<ComponentType>> = {
  contract: lazy(() => import("./contract/routes")),
};
