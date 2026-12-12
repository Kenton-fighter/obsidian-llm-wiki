// Maintainer-only build. The lint adapter consumes the emitted JavaScript directly.
import { createHash } from "node:crypto"
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { stripTypeScriptTypes } from "node:module"
import { resolve } from "node:path"

if (!process.argv[2]) throw new Error("Usage: node scripts/build_llm_wiki.mjs <llm_wiki>")
const checkout = resolve(process.argv[2])
const output = new URL("../vendor/llm_wiki/", import.meta.url)
const hashes = {}
mkdirSync(output, { recursive: true })
for (const name of ["ingest-sanitize", "lint-structural-core", "sources-merge"]) {
  const source = "src/lib/" + name + ".ts"
  const text = readFileSync(resolve(checkout, source), "utf8").replace(/\r\n/g, "\n")
  hashes[name] = createHash("sha256").update(text).digest("hex")
  const js = stripTypeScriptTypes(text, { mode: "transform" })
  const header = "// Generated from nashsu/llm_wiki " + source + " (GPL-3.0, see LICENSE).\n"
  writeFileSync(new URL(name + ".mjs", output), header + js)
}
copyFileSync(resolve(checkout, "LICENSE"), new URL("LICENSE", output))
writeFileSync(new URL("sources.json", output), JSON.stringify(hashes, null, 2) + "\n")
