import assert from "node:assert/strict";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { DEFAULT_APP_ID, mobileConfig, serverUrl } from "../scripts/config.mjs";
import { offlinePage, texts, writeShell } from "../scripts/shell.mjs";

const CATALOGS = fileURLToPath(new URL("../../web/src/i18n", import.meta.url));

test("server address must be the https root of the company server", () => {
  assert.equal(serverUrl(" https://santiye.example.com/ "), "https://santiye.example.com");
  assert.equal(serverUrl("http://10.0.2.2:4173"), "http://10.0.2.2:4173"); // emulator → host
  assert.throws(() => serverUrl(""), /required/);
  assert.throws(() => serverUrl("http://santiye.example.com"), /https/);
  assert.throws(() => serverUrl("https://santiye.example.com/app"), /root/);
  assert.throws(() => serverUrl("santiye"), /not a URL/);
});

test("config loads the server, falls back to the local offline page", () => {
  const config = mobileConfig({ BUILDOWL_MOBILE_SERVER_URL: "https://santiye.example.com" });
  assert.equal(config.appId, DEFAULT_APP_ID);
  assert.equal(config.appName, "BuildOwl");
  assert.deepEqual(config.server, {
    url: "https://santiye.example.com", cleartext: false, errorPath: "offline.html",
  });
  const own = mobileConfig({
    BUILDOWL_MOBILE_SERVER_URL: "http://localhost:4173",
    BUILDOWL_MOBILE_APP_ID: "com.ornekinsaat.santiye", BUILDOWL_MOBILE_APP_NAME: "Örnek Şantiye",
  });
  assert.equal(own.appId, "com.ornekinsaat.santiye");
  assert.equal(own.server.cleartext, true);
  assert.throws(() => mobileConfig({ BUILDOWL_MOBILE_SERVER_URL: "https://a.example.com",
    BUILDOWL_MOBILE_APP_ID: "BuildOwl" }), /reverse-domain/);
});

test("only the named sign-in hosts open inside the app", () => {
  const env = { BUILDOWL_MOBILE_SERVER_URL: "https://santiye.example.com" };
  assert.equal("allowNavigation" in mobileConfig(env).server, false);
  const config = mobileConfig({ ...env, BUILDOWL_MOBILE_SSO_HOSTS: "Kimlik.example.com, giris.example.com" });
  assert.deepEqual(config.server.allowNavigation, ["kimlik.example.com", "giris.example.com"]);
  for (const bad of ["*.example.com", "*", "https://kimlik.example.com", "localhost"]) {
    assert.throws(() => mobileConfig({ ...env, BUILDOWL_MOBILE_SSO_HOSTS: bad }), /exact host/);
  }
});

test("offline page speaks both languages from the web catalogs and retries the server", () => {
  const strings = texts(CATALOGS);
  assert.ok(strings.tr.title && strings.en.title && strings.tr.title !== strings.en.title);
  const html = offlinePage("https://santiye.example.com", {
    tr: { title: "<b>", body: "b", retry: "r" }, en: { title: "t", body: "b", retry: "r" },
  });
  assert.ok(html.includes("&lt;b&gt;") && !html.includes("<b>"));
  assert.ok(html.includes('location.replace("https://santiye.example.com")'));

  const dir = mkdtempSync(join(tmpdir(), "shell-"));
  writeShell(dir, "https://santiye.example.com", strings);
  assert.ok(readFileSync(join(dir, "offline.html"), "utf8").includes(strings.tr.retry));
  assert.ok(readFileSync(join(dir, "index.html"), "utf8").includes("url=https://santiye.example.com"));
});
