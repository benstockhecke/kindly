// Fails when src/api/schema.d.ts is not what the contract (shared/openapi.json) gives: run `npm run gen`.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const out = join(mkdtempSync(join(tmpdir(), "kindly-api-")), "schema.d.ts");
execFileSync("npx", ["openapi-typescript", "../shared/openapi.json", "-o", out], { stdio: "ignore" });
if (readFileSync(out, "utf8") !== readFileSync("src/api/schema.d.ts", "utf8")) {
  console.error("src/api/schema.d.ts differs from shared/openapi.json: run `npm run gen` and commit the result.");
  process.exit(1);
}
console.log("api types match the contract");
