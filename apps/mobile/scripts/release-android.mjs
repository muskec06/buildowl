// Signed Android release (D-141): stamps the version, syncs, builds with Gradle and signs with the
// keystore from the environment. Output: android/app/build/outputs/{bundle,apk}/release/.
import { spawnSync } from "node:child_process";
import { dirname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";

import { androidRelease, buildTools } from "./native.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const android = join(root, "android");
let release;
try {
  // fail before any work when a setting is missing
  if (!isAbsolute(process.env.BUILDOWL_ANDROID_KEYSTORE || "/")) {
    throw new Error("BUILDOWL_ANDROID_KEYSTORE must be an absolute path");
  }
  release = androidRelease(process.env, buildTools(process.env));
} catch (error) {
  console.error(error.message);
  process.exit(2);
}
for (const [command, args, cwd] of [
  ["node", ["scripts/shell.mjs"], root],
  ["npx", ["cap", "sync", "android"], root],
  ["node", ["scripts/native.mjs"], root],
  [join(android, "gradlew"), [release.task], android],
  [...release.sign, android],
]) {
  const run = spawnSync(command, args, { cwd, stdio: "inherit" });
  if (run.error) console.error(run.error.message);
  if (run.status !== 0) process.exit(run.status ?? 1);
}
console.log(`signed: ${join(android, release.output)}`);
