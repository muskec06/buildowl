// Site photos on a phone: take/choose photos (one large, shrunk by the client) → gallery →
// large view, tag edit → filter by tag; then offline: a photo taken without connection waits on
// the device (survives a reload), and is uploaded exactly once when the connection is back;
// finally a punch item opened from a photo is resolved with a fix photo and closed.
// Runs after procurement.e2e.mjs (alphabetical).
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const errors = [];

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

async function jpeg(page, width, height, color) {
  const data = await page.evaluate(
    ([w, h, c]) => {
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = c;
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = "#fff";
      ctx.fillRect(w / 4, h / 4, w / 2, h / 2);
      return canvas.toDataURL("image/jpeg", 0.9).split(",")[1];
    },
    [width, height, color],
  );
  return Buffer.from(data, "base64");
}

let page;
try {
  const context = await browser.newContext({ ...devices["Pixel 7"], locale: "tr-TR" });
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}/site/photos`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("heading", { name: "Şantiye fotoğrafları" }).waitFor();
  check(true, "gallery opens on a phone");
  await page.getByRole("button", { name: "Menüyü aç" }).click();
  await page.getByRole("navigation", { name: "Menü" }).getByRole("link", { name: "Şantiye fotoğrafları" }).click();
  await page.getByRole("navigation", { name: "Menü" }).waitFor({ state: "hidden" });
  check(true, "menu drawer opens and closes on a phone");

  await page.getByRole("button", { name: "Fotoğraf yükle" }).click();
  await page.getByRole("heading", { name: "Fotoğraf yükle" }).waitFor();
  await page.getByLabel(/Etiketler/).fill("e2e-beton");
  const small = await jpeg(page, 800, 600, "#c0392b");
  const large = await jpeg(page, 3000, 2000, "#2980b9");
  const posts = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/api/v1/site/photos") && r.method() === "POST") posts.push(r.postDataBuffer()?.length ?? 0);
  });
  await page.getByLabel("Galeriden seç").setInputFiles([
    { name: "IMG_0001.jpg", mimeType: "image/jpeg", buffer: small },
    { name: "IMG_0002.jpg", mimeType: "image/jpeg", buffer: large },
  ]);
  await page.getByText("Yüklendi").nth(1).waitFor();
  check(posts.length === 2, "two photos uploaded");
  await page.getByLabel("Galeriden seç").setInputFiles([{ name: "IMG_0001.jpg", mimeType: "image/jpeg", buffer: small }]);
  await page.getByText("Zaten yüklenmiş").waitFor();
  check(true, "same photo again is recognised");

  await page.getByRole("button", { name: "Galeriye git" }).click();
  const grid = page.getByRole("list", { name: "Şantiye fotoğrafları" });
  // Other e2e files may add photos too: count only this file's (tagged) ones.
  await page.getByRole("button", { name: "Filtreler" }).click();
  await page.getByLabel("Etiket", { exact: true }).fill("e2e-beton");
  await page.waitForResponse((r) => r.url().includes("/api/v1/site/photos?") && r.url().includes("tag=e2e"));
  await grid.getByRole("img").nth(1).waitFor();
  check((await grid.getByRole("img").count()) === 2, "gallery shows both photos with thumbnails");
  const thumb = await grid.getByRole("img").first().elementHandle();
  const loaded = await page
    .waitForFunction((img) => img.complete && img.naturalWidth > 0, thumb, { timeout: 10_000 })
    .then(() => true, () => false);
  check(loaded, "thumbnail image loads");

  await grid.getByRole("button").first().click();
  const dialog = page.getByRole("dialog");
  const full = dialog.getByRole("img");
  await full.waitFor();
  const width = await full.evaluate((img) => new Promise((ok) => (img.complete ? ok(img.naturalWidth) : (img.onload = () => ok(img.naturalWidth)))));
  check(width <= 2048, `client shrinks large photos (width ${width})`);
  await dialog.getByLabel("Etiketler").fill("e2e-beton, döşeme");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await dialog.waitFor({ state: "detached" });
  check(true, "tags edited");

  await page.getByLabel("Etiket", { exact: true }).fill("döşeme");
  await page.waitForResponse((r) => r.url().includes("/api/v1/site/photos?") && r.url().includes("tag=d"));
  await grid.getByText(/döşeme/).waitFor();
  check((await grid.getByRole("img").count()) === 1, "gallery filters by tag");
  await page.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/site-gallery.png` });

  // --- offline -----------------------------------------------------------------------
  await page.getByRole("button", { name: "Süzgeci temizle" }).click();
  await page.getByRole("button", { name: "Fotoğraf yükle" }).click();
  await page.getByRole("heading", { name: "Fotoğraf yükle" }).waitFor();
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  await page.getByLabel(/Etiketler/).fill("e2e-beton");
  const offlinePhoto = await jpeg(page, 640, 480, "#27ae60");
  const before = posts.length;
  await context.setOffline(true);
  await page.getByLabel("Fotoğraf çek").setInputFiles([{ name: "IMG_0003.jpg", mimeType: "image/jpeg", buffer: offlinePhoto }]);
  await page.getByText("Bağlantı gelince gönderilecek").waitFor();
  check(posts.length === before, "nothing sent while offline");
  await page.getByRole("button", { name: /Çevrimdışı · 1 kayıt bekliyor/ }).waitFor();
  check(true, "header shows the offline queue");

  await page.reload();
  await page.getByRole("heading", { name: "Fotoğraf yükle" }).waitFor();
  await page.getByRole("button", { name: /Çevrimdışı · 1 kayıt bekliyor/ }).waitFor();
  check(true, "app opens offline and the queue survives a reload");

  const uploaded = page.waitForResponse((r) => r.url().endsWith("/api/v1/site/photos") && r.request().method() === "POST");
  await context.setOffline(false);
  check((await uploaded).status() === 201, "queued photo uploaded when back online");
  await page.getByRole("button", { name: /kayıt bekliyor/ }).waitFor({ state: "detached" });
  check(posts.length === before + 1, "queued photo sent exactly once");
  await page.goto(`${base}/site/photos`);
  await page.getByRole("button", { name: "Filtreler" }).click();
  await page.getByLabel("Etiket", { exact: true }).fill("e2e-beton");
  await page.waitForResponse((r) => r.url().includes("/api/v1/site/photos?") && r.url().includes("tag=e2e"));
  await grid.getByRole("img").nth(2).waitFor();
  check((await grid.getByRole("img").count()) === 3, "gallery shows the photo taken offline");

  // Punch list: open from a photo → resolved with a photo of the fix → closed.
  await grid.getByRole("button").first().click();
  await page.getByRole("dialog").getByRole("button", { name: "Eksik iş aç" }).click();
  await page.getByRole("heading", { name: "Yeni eksik iş" }).waitFor();
  await page.getByRole("list", { name: "Fotoğraflar" }).getByRole("img").first().waitFor();
  await page.getByLabel("Başlık").fill("Örnek: e2e kalıp izi");
  await page.getByRole("button", { name: "Kaydet" }).click();
  const title = page.getByRole("heading", { level: 1, name: /EI-\d{4} · Örnek: e2e kalıp izi/ });
  await title.waitFor();
  check(true, "punch item opened from a photo on the phone");
  const fix = await jpeg(page, 640, 480, "#16a085");
  await page.getByLabel("Fotoğraf çek / seç").setInputFiles([{ name: "FIX_0001.jpg", mimeType: "image/jpeg", buffer: fix }]);
  await page.getByText("1 fotoğraf eklenecek").waitFor();
  await page.getByRole("button", { name: "Giderildi olarak işaretle" }).click();
  await page.getByRole("list", { name: "Fotoğraflar" }).getByText("Giderildi").waitFor();
  check(true, "fix reported with its photo");
  await page.getByRole("button", { name: "Geri gönder" }).click();
  await page.getByText("Geri göndermek veya yeniden açmak için not yazın").waitFor();
  check(true, "sending back asks for a note");
  await page.getByRole("button", { name: "Kapat" }).click();
  await page.getByRole("button", { name: "Yeniden aç" }).waitFor();
  check((await page.getByRole("list", { name: "Geçmiş" }).getByRole("listitem").count()) === 3, "history shows open → resolved → closed");
  await page.goto(`${base}/site/punch`);
  await page.getByRole("list", { name: "Eksik işler" }).getByText("Örnek: e2e kalıp izi").waitFor();
  check(await page.getByRole("list", { name: "Eksik işler" }).getByText("Kapandı").first().isVisible(), "punch list shows the closed item");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/site-failure.png` }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
