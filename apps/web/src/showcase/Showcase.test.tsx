import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DesignProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { Showcase } from "./Showcase";

function renderShowcase() {
  return render(
    <I18nProvider>
      <DesignProvider theme="light">
        <Showcase />
      </DesignProvider>
    </I18nProvider>,
  );
}

describe("showcase", () => {
  it("renders every section, formats money and masks hidden amounts", () => {
    renderShowcase();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Bileşen vitrini");
    expect(screen.getByText("12.450.000,00 ₺")).toBeTruthy();
    expect(screen.getAllByLabelText("Tutar yetkiniz yok").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Onayda").length).toBeGreaterThan(0);
  });

  it("switches theme, density and language", () => {
    renderShowcase();
    fireEvent.click(screen.getByRole("button", { name: /Koyu tema/ }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--bo-bg")).toBe("#0e1115");
    fireEvent.click(screen.getByRole("button", { name: "Geniş" }));
    expect(document.documentElement.dataset.density).toBe("comfortable");
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Component showcase");
    expect(screen.getByText("₺12,450,000.00")).toBeTruthy();
  });

  it("labels form controls for screen readers", () => {
    renderShowcase();
    const gross = screen.getByLabelText("Brüt hakediş");
    expect(gross.getAttribute("aria-describedby")).toBeTruthy();
    fireEvent.change(gross, { target: { value: "4.000.000,01" } });
    fireEvent.submit(gross.closest("form")!);
    expect(gross.getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByText("Brüt tutar sözleşmeden kalan tutarı aşıyor")).toBeTruthy();
  });
});
