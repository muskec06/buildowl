import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { DesignProvider } from "@/design";
import { I18nProvider } from "@/i18n";
import { Showcase } from "@/showcase/Showcase";

import "./index.css";

const params = new URLSearchParams(window.location.search);
const theme = params.get("theme") === "dark" ? "dark" : params.get("theme") === "light" ? "light" : undefined;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <I18nProvider>
      <DesignProvider theme={theme}>
        <Showcase />
      </DesignProvider>
    </I18nProvider>
  </StrictMode>,
);
