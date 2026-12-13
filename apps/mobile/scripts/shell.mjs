// Writes the local shell the native app ships (D-139): index.html (required by Capacitor; the
// app loads the server instead) and offline.html, shown when the server cannot be reached.
// Texts come from the web catalogs (apps/web/src/i18n), the language from the device.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { SHELL_DIR, serverUrl } from "./config.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const KEYS = ["mobile.offline.title", "mobile.offline.body", "mobile.offline.retry"];

const escape = (s) =>
  s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function texts(catalogDir) {
  const out = {};
  for (const locale of ["tr", "en"]) {
    const catalog = JSON.parse(readFileSync(join(catalogDir, `${locale}.json`), "utf8"));
    out[locale] = Object.fromEntries(
      KEYS.map((key) => {
        if (typeof catalog[key] !== "string") throw new Error(`missing i18n key ${key} (${locale})`);
        return [key.split(".").pop(), catalog[key]];
      }),
    );
  }
  return out;
}

export function offlinePage(origin, strings) {
  const tr = strings.tr;
  // Turkish in the markup, English swapped in by the script; values are JSON-escaped.
  return `<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>BuildOwl</title>
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 24px;
    font-family: system-ui, sans-serif; background: #f7f7f5; color: #1c1c1a; }
  @media (prefers-color-scheme: dark) { body { background: #1c1c1a; color: #f2f2ee; } }
  main { max-width: 22rem; text-align: center; }
  h1 { font-size: 1.25rem; margin: 0 0 .5rem; }
  p { margin: 0 0 1.5rem; line-height: 1.5; }
  button { font: inherit; padding: .75rem 1.5rem; border-radius: .5rem; border: 0;
    background: #2f5d50; color: #fff; }
</style>
</head>
<body>
<main>
  <h1 id="title">${escape(tr.title)}</h1>
  <p id="body">${escape(tr.body)}</p>
  <button id="retry" type="button">${escape(tr.retry)}</button>
</main>
<script>
  var strings = ${JSON.stringify(strings).replace(/</g, "\\u003c")};
  var lang = (navigator.language || "tr").slice(0, 2) === "tr" ? "tr" : "en";
  document.documentElement.lang = lang;
  ["title", "body", "retry"].forEach(function (k) { document.getElementById(k).textContent = strings[lang][k]; });
  document.getElementById("retry").addEventListener("click", function () { location.replace(${JSON.stringify(origin)}); });
</script>
</body>
</html>
`;
}

export function writeShell(outDir, origin, strings) {
  mkdirSync(outDir, { recursive: true });
  writeFileSync(join(outDir, "offline.html"), offlinePage(origin, strings));
  writeFileSync(
    join(outDir, "index.html"),
    `<!doctype html><meta charset="utf-8" /><meta http-equiv="refresh" content="0; url=${escape(origin)}" />\n`,
  );
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const origin = serverUrl(process.env.BUILDOWL_MOBILE_SERVER_URL);
  writeShell(join(here, "..", SHELL_DIR), origin, texts(join(here, "..", "..", "web", "src", "i18n")));
  console.log(`shell written for ${origin}`);
}
