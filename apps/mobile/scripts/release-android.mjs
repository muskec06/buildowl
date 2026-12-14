// Signed Android release (D-141): stamps the version, syncs, then `cap build android` with the
// keystore from the environment. Output: android/app/build/outputs/{bundle,apk}/release/.
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { androidReleaseArgs } from "./native.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
let args;
try {
  args = androidReleaseArgs(process.env); // fail before any work when a setting is missing
} catch (error) {
  console.error(error.message);
  process.exit(2);
}
for (const command of [["node", ["scripts/shell.mjs"]], ["npx", ["cap", "sync", "android"]],
  ["node", ["scripts/native.mjs"]], ["npx", ["cap", ...args]]]) {
  const run = spawnSync(command[0], command[1], { cwd: root, stdio: "inherit" });
  if (run.status !== 0) process.exit(run.status ?? 1);
}
