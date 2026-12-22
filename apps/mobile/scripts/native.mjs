// Version and release helpers for the generated native projects (D-141).
// One version source: the repository's pyproject.toml (the server release). The store build
// number adds BUILDOWL_MOBILE_BUILD (0–99) for re-submitting the same release.
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const ROOT = join(here, "..");

/** {name: "1.4.2", code: 1040200 + build} from the pyproject text. */
export function appVersion(pyproject, build = "0") {
  const match = /^version\s*=\s*"(\d+)\.(\d+)\.(\d+)"/m.exec(pyproject);
  if (!match) throw new Error("pyproject.toml has no X.Y.Z version");
  const [major, minor, patch] = match.slice(1).map(Number);
  if (minor > 99 || patch > 99) throw new Error("minor and patch must be at most 99");
  const extra = Number(build || "0");
  if (!Number.isInteger(extra) || extra < 0 || extra > 99) {
    throw new Error("BUILDOWL_MOBILE_BUILD must be 0..99");
  }
  const code = ((major * 100 + minor) * 100 + patch) * 100 + extra;
  if (code < 1) throw new Error("version code must be positive (version 0.0.0 with build 0)");
  return { name: `${major}.${minor}.${patch}`, code };
}

function replaceAll(text, pattern, value, what) {
  if (!pattern.test(text)) throw new Error(`${what} not found`);
  return text.replace(new RegExp(pattern.source, "gm"), value);
}

export function patchAndroid(gradle, version) {
  let out = replaceAll(gradle, /versionCode \d+/, `versionCode ${version.code}`, "versionCode");
  out = replaceAll(out, /versionName "[^"]*"/, `versionName "${version.name}"`, "versionName");
  return out;
}

export function patchIos(pbxproj, version) {
  let out = replaceAll(pbxproj, /MARKETING_VERSION = [^;]+;/, `MARKETING_VERSION = ${version.name};`,
    "MARKETING_VERSION");
  out = replaceAll(out, /CURRENT_PROJECT_VERSION = [^;]+;/,
    `CURRENT_PROJECT_VERSION = ${version.code};`, "CURRENT_PROJECT_VERSION");
  return out;
}

/** Gradle task and signing command of a release; the keystore comes from the environment only
 * (never the repo) and the passwords stay in it (never on a command line). We sign ourselves:
 * `cap build` needs apksigner on the PATH and signs bundles with SHA-1. */
export function androidRelease(env, tools = "") {
  const need = ["BUILDOWL_ANDROID_KEYSTORE", "BUILDOWL_ANDROID_KEYSTORE_PASSWORD",
    "BUILDOWL_ANDROID_KEY_ALIAS", "BUILDOWL_ANDROID_KEY_PASSWORD"];
  const missing = need.filter((name) => !(env[name] ?? "").trim());
  if (missing.length) throw new Error(`signing settings missing: ${missing.join(", ")}`);
  const type = (env.BUILDOWL_ANDROID_RELEASE_TYPE ?? "AAB").toUpperCase();
  const [keystore, alias] = [env.BUILDOWL_ANDROID_KEYSTORE, env.BUILDOWL_ANDROID_KEY_ALIAS];
  if (type === "APK") {
    const dir = join("app", "build", "outputs", "apk", "release");
    const output = join(dir, "app-release-signed.apk");
    return { task: "assembleRelease", output, sign: [join(tools, "apksigner"), [
      "sign", "--ks", keystore, "--ks-key-alias", alias,
      "--ks-pass", "env:BUILDOWL_ANDROID_KEYSTORE_PASSWORD", "--key-pass", "env:BUILDOWL_ANDROID_KEY_PASSWORD",
      "--in", join(dir, "app-release-unsigned.apk"), "--out", output]] };
  }
  if (type === "AAB") {
    const dir = join("app", "build", "outputs", "bundle", "release");
    const output = join(dir, "app-release-signed.aab");
    return { task: "bundleRelease", output, sign: ["jarsigner", [
      "-sigalg", "SHA256withRSA", "-digestalg", "SHA-256", "-keystore", keystore,
      "-storepass:env", "BUILDOWL_ANDROID_KEYSTORE_PASSWORD", "-keypass:env", "BUILDOWL_ANDROID_KEY_PASSWORD",
      "-signedjar", output, join(dir, "app-release.aab"), alias]] };
  }
  throw new Error("BUILDOWL_ANDROID_RELEASE_TYPE: AAB or APK");
}

/** Newest build-tools folder of the Android SDK (apksigner is there, not on the PATH). */
export function buildTools(env) {
  const sdk = env.ANDROID_HOME || env.ANDROID_SDK_ROOT;
  const root = sdk ? join(sdk, "build-tools") : "";
  if (!root || !existsSync(root)) throw new Error("ANDROID_HOME must name an Android SDK with build-tools");
  const versions = readdirSync(root).sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  if (!versions.length) throw new Error("the Android SDK has no build-tools");
  return join(root, versions.at(-1));
}

export function stampVersions(root, version) {
  const done = [];
  const gradle = join(root, "android", "app", "build.gradle");
  if (existsSync(gradle)) {
    writeFileSync(gradle, patchAndroid(readFileSync(gradle, "utf8"), version));
    done.push("android");
  }
  const pbx = join(root, "ios", "App", "App.xcodeproj", "project.pbxproj");
  if (existsSync(pbx)) {
    writeFileSync(pbx, patchIos(readFileSync(pbx, "utf8"), version));
    done.push("ios");
  }
  return done;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const pyproject = readFileSync(join(ROOT, "..", "..", "pyproject.toml"), "utf8");
  const version = appVersion(pyproject, process.env.BUILDOWL_MOBILE_BUILD);
  const done = stampVersions(ROOT, version);
  console.log(`version ${version.name} (${version.code}): ${done.join(", ") || "no native project"}`);
}
