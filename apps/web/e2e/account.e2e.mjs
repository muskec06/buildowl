// Forgotten password by e-mail, own language and two-step verification (faz-19/02).
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const USER = "e2e-hesap@example.com";
const browser = await chromium.launch();
const errors = [];

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

/** The code an authenticator app shows (RFC 6238, SHA-1, 30 s). */
function totp(secret) {
  const bits = [...secret].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const mac = createHmac("sha1", key).update(counter).digest();
  const at = mac[19] & 15;
  return String((mac.readUInt32BE(at) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

/** Mails received: a file written by tests/fake_smtp.py, or Mailpit's API (server rehearsal). */
async function mails() {
  const pit = process.env.E2E_MAILPIT;
  if (!pit) return readFileSync(process.env.E2E_MAILS, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const found = (await (await fetch(`${pit}/api/v1/messages?limit=200`)).json()).messages;
  return Promise.all(
    found.map(async (m) => ({ to: m.To.map((a) => a.Address), text: (await (await fetch(`${pit}/api/v1/message/${m.ID}`)).json()).Text })),
  );
}

async function mailTo(address) {
  for (let i = 0; i < 40; i += 1) {
    const found = (await mails()).find((m) => m.to.includes(address));
    if (found) return found;
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("e2e: no mail");
}

let page;
try {
  const context = await browser.newContext({ locale: "tr-TR" });
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  // An account made by the administrator (through the API; admin.e2e covers the screen).
  const admin = await browser.newContext();
  await admin.request.post(`${base}/api/v1/auth/login`, { data: { email: process.env.E2E_EMAIL, password: process.env.E2E_PASSWORD } });
  const made = await admin.request.post(`${base}/api/v1/admin/users`, { data: { email: USER, display_name: "Örnek Hesap", password: "yoneticinin-verdigi", roles: ["viewer"] } });
  check(made.status() === 201, "account created");

  await page.goto(`${base}/`);
  await page.getByRole("button", { name: "Parolamı unuttum" }).click();
  await page.getByLabel("E-posta").fill(USER);
  await page.getByRole("button", { name: "Bağlantı gönder" }).click();
  await page.getByText(/bağlantı gönderildi/).waitFor();
  const link = (await mailTo(USER)).text.match(/http\S+\/reset-password#\S+/)[0];
  check(true, "the reset link arrives by mail");
  await page.goto(link);
  const password = "yeni-uzun-bir-parola";
  await page.getByLabel("Yeni parola", { exact: true }).fill(password);
  await page.getByLabel("Yeni parola (tekrar)").fill(password);
  await page.getByRole("button", { name: "Parolayı değiştir" }).click();
  await page.getByText(/Parolanız değiştirildi/).waitFor();
  await page.getByRole("button", { name: "Giriş ekranı" }).click();

  const signIn = async () => {
    await page.getByLabel("E-posta").fill(USER);
    await page.getByLabel("Parola").fill(password);
    await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  };
  await signIn();
  await page.getByRole("link", { name: "Örnek Hesap" }).click();
  await page.getByRole("heading", { name: "Hesabım" }).waitFor();
  check(true, "signed in with the new password, account page opens from the name");

  await page.getByRole("button", { name: "Aç", exact: true }).click();
  await page.getByRole("img", { name: /karekod/ }).waitFor();
  const secret = (await page.locator("code").textContent()).replace(/\s/g, "");
  await page.getByLabel("Uygulamadaki kod").fill(totp(secret));
  await page.getByRole("button", { name: "Doğrula ve aç" }).click();
  await page.getByText("İki adımlı doğrulama açıldı").first().waitFor();
  const codes = await page.getByRole("dialog").getByRole("listitem").allTextContents();
  check(codes.length === 10, "recovery codes are shown once");
  await page.getByRole("button", { name: "Kaydettim" }).click();
  check(true, "two-step verification enrolled");

  await page.getByRole("combobox", { name: "Dil" }).click();
  await page.getByRole("option", { name: "English" }).click();
  await page.getByRole("heading", { name: "My account" }).waitFor();
  check(await page.getByRole("link", { name: "Contracts" }).isVisible(), "the interface speaks the chosen language");

  await page.getByRole("button", { name: "End all sessions" }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).waitFor();
  check(true, "all sessions ended, the login screen keeps the language");
  await page.getByLabel("Email").fill(USER);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.locator('input[name="otp"]').fill(totp(secret));
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("link", { name: "Örnek Hesap" }).waitFor();
  check(true, "signing in asks for the code");

  const lostPhone = async () => {
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.getByLabel("Email").fill(USER);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await page.getByRole("button", { name: "I do not have my phone" }).click();
    await page.getByLabel("Recovery code").fill(codes[0]);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
  };
  await lostPhone();
  await page.getByRole("link", { name: "Örnek Hesap" }).waitFor();
  check(true, "a recovery code signs in without the phone");
  await lostPhone();
  await page.getByRole("alert").waitFor();
  check(await page.getByLabel("Recovery code").isVisible(), "the same recovery code does not work twice");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/account-failure.png` });
  throw error;
} finally {
  await browser.close();
}
