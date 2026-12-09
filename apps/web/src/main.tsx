import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "@/app/App";
import { DesignProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import "./index.css";

const params = new URLSearchParams(window.location.search);
const theme = params.get("theme") === "dark" ? "dark" : params.get("theme") === "light" ? "light" : undefined;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <I18nProvider>
      <DesignProvider theme={theme}>
        <App />
      </DesignProvider>
    </I18nProvider>
  </StrictMode>,
);

if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => void navigator.serviceWorker.register("/sw.js"));
}
