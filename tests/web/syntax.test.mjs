import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { SITE, scripts } from "./site.mjs";

// The page scripts need the browser, so the other tests don't load them: here we at least check
// that every file can be read (one extra parenthesis leaves the page blank).
for (const { name } of scripts()) {
  test(`${name} has no syntax errors`, () => {
    const path = fileURLToPath(new URL(`js/${name}`, SITE));
    assert.doesNotThrow(() => execFileSync(process.execPath, ["--check", path], { stdio: "pipe" }));
  });
}
