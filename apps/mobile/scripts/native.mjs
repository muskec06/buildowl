// Version and release helpers for the generated native projects (D-141).
// One version source: the repository's pyproject.toml (the server release). The store build
// number adds BUILDOWL_MOBILE_BUILD (0–99) for re-submitting the same release.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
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

/** Arguments for `cap build android`, keystore from the environment only (never the repo). */
export function androidReleaseArgs(env) {
  const need = ["BUILDOWL_ANDROID_KEYSTORE", "BUILDOWL_ANDROID_KEYSTORE_PASSWORD",
    "BUILDOWL_ANDROID_KEY_ALIAS", "BUILDOWL_ANDROID_KEY_PASSWORD"];
  const missing = need.filter((name) => !(env[name] ?? "").trim());
  if (missing.length) throw new Error(`signing settings missing: ${missing.join(", ")}`);
  const type = (env.BUILDOWL_ANDROID_RELEASE_TYPE ?? "AAB").toUpperCase();
  if (!["AAB", "APK"].includes(type)) throw new Error("BUILDOWL_ANDROID_RELEASE_TYPE: AAB or APK");
  return [
    "build", "android", "--androidreleasetype", type, "--signing-type", "apksigner",
    "--keystorepath", env.BUILDOWL_ANDROID_KEYSTORE,
    "--keystorepass", env.BUILDOWL_ANDROID_KEYSTORE_PASSWORD,
    "--keystorealias", env.BUILDOWL_ANDROID_KEY_ALIAS,
    "--keystorealiaspass", env.BUILDOWL_ANDROID_KEY_PASSWORD,
  ];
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
  if (process.argv[2] === "release-args") {
    process.stdout.write(JSON.stringify(androidReleaseArgs(process.env)));
  } else {
    const done = stampVersions(ROOT, version);
    console.log(`version ${version.name} (${version.code}): ${done.join(", ") || "no native project"}`);
  }
}
