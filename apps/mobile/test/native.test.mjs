import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { androidReleaseArgs, appVersion, patchAndroid, patchIos, stampVersions } from "../scripts/native.mjs";

const PYPROJECT = '[project]\nname = "buildowl"\nversion = "1.4.2"\n';

test("one version source: pyproject, build number for re-submits", () => {
  assert.deepEqual(appVersion(PYPROJECT), { name: "1.4.2", code: 1040200 });
  assert.deepEqual(appVersion(PYPROJECT, "3"), { name: "1.4.2", code: 1040203 });
  assert.ok(appVersion('version = "1.10.0"').code > appVersion('version = "1.9.99"', "99").code);
  assert.throws(() => appVersion('version = "1.4"'), /X\.Y\.Z/);
  assert.throws(() => appVersion(PYPROJECT, "100"), /0\.\.99/);
  assert.throws(() => appVersion('version = "1.100.0"'), /at most 99/);
});

test("native projects get the version stamped", () => {
  const v = { name: "1.4.2", code: 1040200 };
  const gradle = 'defaultConfig {\n        versionCode 1\n        versionName "1.0"\n}';
  assert.equal(patchAndroid(gradle, v), 'defaultConfig {\n        versionCode 1040200\n        versionName "1.4.2"\n}');
  const pbx = "MARKETING_VERSION = 1.0;\nCURRENT_PROJECT_VERSION = 1;\nMARKETING_VERSION = 1.0;\n";
  assert.equal(patchIos(pbx, v).match(/1\.4\.2/g).length, 2);
  assert.ok(patchIos(pbx, v).includes("CURRENT_PROJECT_VERSION = 1040200;"));
  assert.throws(() => patchAndroid("nothing", v), /versionCode not found/);

  const root = mkdtempSync(join(tmpdir(), "native-"));
  assert.deepEqual(stampVersions(root, v), []);
  mkdirSync(join(root, "android", "app"), { recursive: true });
  writeFileSync(join(root, "android", "app", "build.gradle"), gradle);
  assert.deepEqual(stampVersions(root, v), ["android"]);
  assert.ok(readFileSync(join(root, "android", "app", "build.gradle"), "utf8").includes("1040200"));
});

test("signing comes from the environment only, every setting required", () => {
  const env = {
    BUILDOWL_ANDROID_KEYSTORE: "/secure/release.jks", BUILDOWL_ANDROID_KEYSTORE_PASSWORD: "p1",
    BUILDOWL_ANDROID_KEY_ALIAS: "buildowl", BUILDOWL_ANDROID_KEY_PASSWORD: "p2",
  };
  const args = androidReleaseArgs(env);
  assert.deepEqual(args.slice(0, 4), ["build", "android", "--androidreleasetype", "AAB"]);
  assert.ok(args.includes("/secure/release.jks") && args.includes("buildowl"));
  assert.equal(androidReleaseArgs({ ...env, BUILDOWL_ANDROID_RELEASE_TYPE: "apk" })[3], "APK");
  assert.throws(() => androidReleaseArgs({ ...env, BUILDOWL_ANDROID_KEY_PASSWORD: " " }),
    /BUILDOWL_ANDROID_KEY_PASSWORD/);
  assert.throws(() => androidReleaseArgs({ ...env, BUILDOWL_ANDROID_RELEASE_TYPE: "ipa" }), /AAB or APK/);
});
