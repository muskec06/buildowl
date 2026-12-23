// Administration (faz-19/01): add a project and a user, the user signs in, the account is closed.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const errors = [];
const USER = "e2e-santiye@example.com";

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

async function signIn(email, password) {
  const context = await browser.newContext({ locale: "tr-TR" });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}/`);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(password);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  return page;
}

let admin;
try {
  admin = await signIn(process.env.E2E_EMAIL, process.env.E2E_PASSWORD);
  await admin.getByRole("navigation", { name: "Menü" }).getByRole("link", { name: "Yönetim" }).click();
  await admin.getByRole("heading", { name: "Kullanıcılar" }).waitFor();

  await admin.getByRole("link", { name: "Projeler", exact: true }).click();
  await admin.getByRole("button", { name: "Proje ekle" }).click();
  await admin.getByLabel("Kod").fill("ZZ-E2E");
  await admin.getByLabel("Ad", { exact: true }).fill("Örnek şantiye projesi");
  await admin.getByRole("button", { name: "Kaydet" }).click();
  await admin.getByRole("cell", { name: "ZZ-E2E", exact: true }).waitFor();
  check(true, "administrator adds a project");

  await admin.getByRole("link", { name: "Kullanıcılar" }).click();
  await admin.getByRole("button", { name: "Kullanıcı ekle" }).click();
  const dialog = admin.getByRole("dialog");
  await dialog.getByLabel("Ad soyad").fill("Örnek Şantiye Şefi");
  await dialog.getByLabel("E-posta").fill(USER);
  await dialog.getByRole("button", { name: "Parola üret" }).click();
  const password = await dialog.getByLabel("İlk parola").inputValue();
  await dialog.getByRole("button", { name: "Proje rolü ekle" }).click();
  await dialog.getByRole("combobox", { name: "Proje 1" }).click();
  await admin.getByRole("option", { name: /ZZ-E2E/ }).click();
  await dialog.getByRole("combobox", { name: "Rol 1" }).click();
  await admin.getByRole("option", { name: "Şantiye" }).click();
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await dialog.waitFor({ state: "detached" });
  check(await admin.getByText("ZZ-E2E: Şantiye").isVisible(), "the new user is listed with the project role");

  // Settings: a rate for this project only, a cost code, an approval rule and a module switch.
  const saved = async () => admin.getByRole("dialog").waitFor({ state: "detached" });
  await admin.getByRole("link", { name: "Ayarlar", exact: true }).click();
  await admin.getByRole("combobox", { name: "Kapsam" }).click();
  await admin.getByRole("option", { name: /ZZ-E2E/ }).click();
  await admin.getByRole("button", { name: "Düzenle — Teminat kesintisi" }).click();
  await admin.getByLabel("Değer").fill("7,5");
  await admin.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await saved();
  const retention = admin.getByRole("row", { name: /Teminat kesintisi/ });
  await retention.getByText("%7,5").waitFor();
  check(await retention.getByText("Proje", { exact: true }).isVisible(), "a project gets its own retention rate");

  await admin.getByRole("link", { name: "Gider türleri", exact: true }).click();
  await admin.getByRole("button", { name: "Gider türü ekle" }).click();
  await admin.getByLabel("Kod").fill("E2E-T");
  await admin.getByLabel("Ad", { exact: true }).fill("Örnek yeni tür");
  await admin.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await saved();
  await admin.getByRole("button", { name: "Sil — E2E-T" }).click();
  await admin.getByRole("cell", { name: "E2E-T", exact: true }).waitFor({ state: "detached" });
  check(true, "an unused cost code is added and deleted");

  await admin.getByRole("link", { name: "Onay kuralları", exact: true }).click();
  const claims = admin.getByRole("row", { name: /^Bütçe/ });
  await claims.getByRole("button").click();
  await admin.getByRole("button", { name: "Kural ekle" }).click();
  await admin.getByRole("combobox", { name: "Rol" }).click();
  await admin.getByRole("option", { name: "Yönetici" }).click();
  await admin.getByLabel(/Bu tutarın üstünde/).fill("1000000");
  await admin.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await saved();
  await claims.getByText(/1\.000\.000,00/).waitFor();
  check(true, "an approval rule with a limit is saved");
  await claims.getByRole("button").click();
  await admin.getByRole("button", { name: "Kuralı kaldır" }).click();
  await admin.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await saved();

  await admin.getByRole("link", { name: "Modüller", exact: true }).click();
  await admin.getByRole("button", { name: "Kapat — İş programı" }).click();
  await admin.getByRole("dialog").getByRole("button", { name: "Modülü kapat" }).click();
  await admin.getByRole("button", { name: "Aç — İş programı" }).waitFor();
  const menuLink = admin.getByRole("navigation", { name: "Menü" }).getByRole("link", { name: "İş programı" });
  await menuLink.waitFor({ state: "detached" });
  await admin.getByRole("button", { name: "Aç — İş programı" }).click();
  await menuLink.waitFor();
  check(true, "a module is switched off and on");
  await admin.getByRole("link", { name: "Kullanıcılar" }).click();

  const user = await signIn(USER, password);
  await user.getByLabel("Şimdiki parola").fill(password);
  await user.getByLabel("Yeni parola", { exact: true }).fill("kendi-uzun-parolam");
  await user.getByLabel("Yeni parola (tekrar)").fill("kendi-uzun-parolam");
  await user.getByRole("button", { name: "Parolayı değiştir" }).click();
  const menu = user.getByRole("navigation", { name: "Menü" });
  await menu.waitFor();
  check((await menu.getByRole("combobox").textContent())?.includes("ZZ-E2E"), "the new user chooses a password and sees only that project");
  check((await menu.getByRole("link", { name: "Yönetim" }).count()) === 0, "no administration for the site role");

  await admin.getByText("Örnek Şantiye Şefi").click();
  await dialog.getByRole("button", { name: "Hesabı kapat" }).click();
  await dialog.getByText(/açık oturumları kapanır/).waitFor();
  await dialog.getByRole("button", { name: "Hesabı kapat" }).click();
  await dialog.getByRole("button", { name: "Hesabı aç" }).waitFor();
  await user.reload();
  await user.getByRole("button", { name: "Giriş yap", exact: true }).waitFor();
  check(true, "closing the account ends the open session");

  // Leave the later tests with the project they expect.
  await dialog.getByRole("button", { name: "Vazgeç" }).click();
  await admin.getByRole("link", { name: "Projeler", exact: true }).click();
  await admin.getByRole("button", { name: "Düzenle — ZZ-E2E" }).click();
  await admin.getByLabel("Proje açık").uncheck();
  await admin.getByRole("button", { name: "Kaydet" }).click();
  await admin.getByRole("cell", { name: "Kapalı" }).waitFor();
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await admin?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/admin-failure.png` });
  throw error;
} finally {
  await browser.close();
}
