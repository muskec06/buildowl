import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App, createQueryClient } from "@/app/App";
import { DesignProvider } from "@/design";
import { I18nProvider } from "@/i18n";

const json = (body: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const ME = {
  id: "u1", org_id: "o1", email: "kullanici@example.com", display_name: "Örnek Kullanıcı", locale: null, totp_enabled: false,
  has_password: true, must_change_password: false, permissions: [], project_permissions: {}, recovery_codes_left: 0,
};
const SHELL = { modules: [], menu: [], projects: [], document_types: [], widgets: [], permissions: [] };
type Call = { route: string; body: unknown };

function start(path: string, routes: Record<string, () => Response>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const route = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ route, body: text ? JSON.parse(text) : undefined });
      if (routes[route]) return routes[route]();
      if (route === "GET /auth/me") return json(ME);
      if (route === "GET /shell") return json(SHELL);
      if (route === "GET /auth/config") return json({ password_reset: true });
      if (route.startsWith("GET")) return json([]);
      return json(null, 204);
    }),
  );
  window.history.pushState({}, "", path);
  render(
    <I18nProvider>
      <DesignProvider theme="light">
        <App client={createQueryClient({ defaultOptions: { queries: { retry: false } } })} />
      </DesignProvider>
    </I18nProvider>,
  );
  return calls;
}

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const signedOut = () => json({ detail: { code: "not_authenticated" } }, 401);

beforeEach(() => localStorage.clear());
afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState({}, "", "/");
});

describe("own account", () => {
  it("replaces a password given by the administrator before anything else", async () => {
    let must = true;
    const calls = start("/", {
      "GET /auth/me": () => json({ ...ME, must_change_password: must }),
      "POST /auth/password": () => {
        must = false;
        return json(null, 204);
      },
    });
    expect(await screen.findByText("Yeni parola belirleyin")).toBeTruthy();
    expect(calls.some((c) => c.route === "GET /shell")).toBe(false);
    type("Şimdiki parola", "verilen-parola");
    type("Yeni parola", "kendi-uzun-parolam");
    type("Yeni parola (tekrar)", "baska-uzun-parola");
    press("Parolayı değiştir");
    expect(await screen.findByText("Parolalar aynı değil")).toBeTruthy();
    type("Yeni parola (tekrar)", "kendi-uzun-parolam");
    press("Parolayı değiştir");
    expect(await screen.findByRole("navigation", { name: "Menü" })).toBeTruthy();
    expect(calls.find((c) => c.route === "POST /auth/password")?.body).toEqual({ current_password: "verilen-parola", new_password: "kendi-uzun-parolam" });
  });

  it("a wrong current password is an error, not the end of the session", async () => {
    start("/account", { "POST /auth/password": () => json({ detail: { code: "invalid_credentials" } }, 401) });
    await screen.findByRole("heading", { name: "Hesabım" });
    type("Şimdiki parola", "yanlis");
    type("Yeni parola", "kendi-uzun-parolam");
    type("Yeni parola (tekrar)", "kendi-uzun-parolam");
    press("Parolayı değiştir");
    expect(await screen.findByText("Parola veya doğrulama kodu hatalı")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Hesabım" })).toBeTruthy();
  });

  it("enrols two-step verification with a QR code", async () => {
    let on = false;
    const calls = start("/account", {
      "GET /auth/me": () => json({ ...ME, totp_enabled: on }),
      "POST /auth/totp/setup": () => json({ secret: "ABCDEFGHABCDEFGH", uri: "otpauth://totp/BuildOwl:x?secret=ABCDEFGHABCDEFGH" }),
      "POST /auth/totp/confirm": () => {
        on = true;
        return json({ codes: ["abcd-efgh-jkmn-pqrs", "0000-1111-2222-3333"] });
      },
    });
    await screen.findByRole("heading", { name: "Hesabım" });
    press("Aç");
    expect(await screen.findByRole("img", { name: /karekod/ })).toBeTruthy();
    expect(screen.getByText("ABCD EFGH ABCD EFGH")).toBeTruthy();
    type("Uygulamadaki kod", "123456");
    press("Doğrula ve aç");
    const dialog = await screen.findByRole("dialog", { name: "Kurtarma kodları" });
    expect(dialog.textContent).toContain("abcd-efgh-jkmn-pqrs");
    fireEvent.keyDown(dialog, { key: "Escape" }); // shown once: closing takes a decision
    expect(screen.getByText("0000-1111-2222-3333")).toBeTruthy();
    press("Kaydettim");
    expect(await screen.findByRole("button", { name: "Yeni kurtarma kodları" })).toBeTruthy();
    expect(screen.queryByText("0000-1111-2222-3333")).toBeNull();
    expect(calls.find((c) => c.route === "POST /auth/totp/confirm")?.body).toEqual({ code: "123456" });
  });

  it("gives new recovery codes for the password and a code", async () => {
    const calls = start("/account", {
      "GET /auth/me": () => json({ ...ME, totp_enabled: true, recovery_codes_left: 2 }),
      "POST /auth/totp/recovery-codes": () => json({ codes: ["aaaa-bbbb-cccc-dddd"] }),
    });
    expect(await screen.findByText(/Kalan kurtarma kodu: 2 — Kurtarma kodlarınız azaldı/)).toBeTruthy();
    press("Yeni kurtarma kodları");
    fireEvent.change(document.querySelector('form input[name="code"]')!.closest("form")!.querySelector('input[name="password"]')!, { target: { value: "parolam" } });
    type("Doğrulama kodu veya kurtarma kodu", "eski-kod");
    press("Yeni kurtarma kodları");
    expect(await screen.findByText("aaaa-bbbb-cccc-dddd")).toBeTruthy();
    expect(calls.find((c) => c.route === "POST /auth/totp/recovery-codes")?.body).toEqual({ password: "parolam", code: "eski-kod" });
  });

  it("signs in with a recovery code when the phone is lost", async () => {
    let answers = 0;
    const calls = start("/", {
      "GET /auth/me": signedOut,
      "POST /auth/login": () => json({ detail: { code: answers++ ? "invalid_totp" : "totp_required" } }, 401),
    });
    await screen.findByLabelText("E-posta");
    type("E-posta", "kullanici@example.com");
    type("Parola", "parolam");
    press("Giriş yap");
    fireEvent.click(await screen.findByRole("button", { name: "Telefonum yanımda değil" }));
    type("Kurtarma kodu", "abcd-efgh-jkmn-pqrs");
    press("Giriş yap");
    await waitFor(() => expect(calls.filter((c) => c.route === "POST /auth/login")).toHaveLength(2));
    expect(calls.findLast((c) => c.route === "POST /auth/login")?.body).toMatchObject({ otp: "abcd-efgh-jkmn-pqrs" });
  });

  it("speaks the stored language, also before the next sign-in", async () => {
    start("/account", { "GET /auth/me": () => json({ ...ME, locale: "en-US" }) });
    expect(await screen.findByRole("heading", { name: "My account" })).toBeTruthy();
    expect(document.documentElement.lang).toBe("en");
    expect(localStorage.getItem("buildowl.locale")).toBe("en");
  });

  it("hides the password of a company account", async () => {
    start("/account", { "GET /auth/me": () => json({ ...ME, has_password: false }) });
    expect(await screen.findByText(/firma hesabıyla giriş yapar/)).toBeTruthy();
    expect(screen.queryByLabelText("Şimdiki parola")).toBeNull();
  });
});

describe("forgotten password", () => {
  it("asks for the link", async () => {
    const calls = start("/", { "GET /auth/me": signedOut });
    fireEvent.click(await screen.findByRole("button", { name: "Parolamı unuttum" }));
    type("E-posta", "kullanici@example.com");
    press("Bağlantı gönder");
    expect(await screen.findByText(/kayıtlı bir hesap varsa/)).toBeTruthy();
    expect(calls.find((c) => c.route === "POST /auth/password/forgot")?.body).toEqual({ email: "kullanici@example.com" });
  });

  it("is not offered while the server cannot send mail", async () => {
    start("/", { "GET /auth/me": signedOut, "GET /auth/config": () => json({ password_reset: false }) });
    await screen.findByLabelText("Parola");
    await waitFor(() => expect(screen.queryByRole("button", { name: "Parolamı unuttum" })).toBeNull());
  });

  it("sets the password with the token of the link", async () => {
    const calls = start("/reset-password#tok.en", { "GET /auth/me": signedOut });
    type("Yeni parola", "kendi-uzun-parolam");
    type("Yeni parola (tekrar)", "kendi-uzun-parolam");
    press("Parolayı değiştir");
    expect(await screen.findByText(/Parolanız değiştirildi/)).toBeTruthy();
    expect(calls.find((c) => c.route === "POST /auth/password/reset")?.body).toEqual({ token: "tok.en", new_password: "kendi-uzun-parolam" });
  });
});
