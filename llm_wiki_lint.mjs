// Load plain JavaScript by default. An explicit checkout can also use native TS support.
import { readFileSync } from "node:fs"
import { resolve } from "node:path"
import { pathToFileURL } from "node:url"

const bundled = new URL("./vendor/llm_wiki/", import.meta.url)
const checkout = process.argv[2]
const native = checkout && process.features.typescript
if (checkout && !native) {
  const { createHash } = await import("node:crypto")
  const hashes = JSON.parse(readFileSync(new URL("sources.json", bundled), "utf8"))
  for (const [name, expected] of Object.entries(hashes)) {
    const source = readFileSync(resolve(checkout, "src/lib", name + ".ts"), "utf8")
    const actual = createHash("sha256").update(source.replace(/\r\n/g, "\n")).digest("hex")
    if (actual !== expected) {
      throw new Error(name + " 与预编译版本不同。使用 lint --llm-wiki 可单独运行随附版本。")
    }
  }
}
function load(name) {
  if (native) return import(pathToFileURL(resolve(checkout, "src/lib", name + ".ts")).href)
  return import(new URL(name + ".mjs", bundled))
}
const { computeStructuralLint } = await load("lint-structural-core")
const { sanitizeIngestedFileContent } = await load("ingest-sanitize")
const { parseFrontmatterArray, mergeSourcesLists } = await load("sources-merge")

const pages = JSON.parse(readFileSync(0, "utf8"))
const suggestions = []
for (const page of pages) {
  const current = sanitizeIngestedFileContent(page.content)
  if (current !== page.content) {
    const lines = current.split(/\r?\n/)
    const original = page.content.split(/\r?\n/)
    const index = original.findIndex((line, i) => line !== lines[i])
    if (index >= 0) {
      suggestions.push(page.shortName + " L" + (index + 1) + " 格式建议：" +
        original[index].slice(0, 120) + " → " + (lines[index] ?? "").slice(0, 120))
    }
  }
  if (!page.previous) continue
  for (const field of ["sources", "tags", "aliases", "related"]) {
    const existing = parseFrontmatterArray(page.previous, field)
    const incoming = parseFrontmatterArray(current, field)
    const retained = mergeSourcesLists([], incoming)
    const missing = mergeSourcesLists(retained, existing).slice(retained.length)
    if (missing.length) {
      suggestions.push(page.shortName + " 与 HEAD 相比，" + field + " 减少：" + missing.join("、"))
    }
  }
}

const byName = new Map(pages.map(page => [page.shortName, page]))
for (const finding of computeStructuralLint(pages)) {
  const { page, type, brokenTarget, suggestedTarget, suggestedSource } = finding
  if (type === "broken-link" && suggestedTarget && suggestedTarget !== page &&
      byName.get(page).broken.includes(brokenTarget)) {
    suggestions.push(page + " 的 [[" + brokenTarget + "]] 可能指向 " + suggestedTarget)
  } else if (type === "orphan" && suggestedSource && byName.get(page).orphan) {
    suggestions.push("建议核对入链：" + suggestedSource + " → " + page)
  } else if (type === "no-outlinks" && suggestedTarget) {
    suggestions.push("建议核对出链：" + page + " → " + suggestedTarget)
  }
}
process.stdout.write(JSON.stringify(suggestions))
