// Capacitor shell (D-139): the app opens the company's own BuildOwl server; the web code is not
// bundled. Build-time settings come from the environment (see docs/MOBIL.md):
//   BUILDOWL_MOBILE_SERVER_URL  https address of the company's server (required to sync)
//   BUILDOWL_MOBILE_APP_ID      store identifier (default app.buildowl.mobile)
//   BUILDOWL_MOBILE_SSO_HOSTS   host(s) of the identity provider, comma separated (single sign-on)
//   BUILDOWL_MOBILE_APP_NAME    name under the icon (default BuildOwl)
import type { CapacitorConfig } from "@capacitor/cli";

import { mobileConfig } from "./scripts/config.mjs";

const config: CapacitorConfig = mobileConfig(process.env);

export default config;
