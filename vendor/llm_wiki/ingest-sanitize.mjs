// Generated from nashsu/llm_wiki src/lib/ingest-sanitize.ts (GPL-3.0, see LICENSE).
export function sanitizeIngestedFileContent(content) {
    let cleaned = content;
    cleaned = stripOuterCodeFence(cleaned);
    cleaned = stripFrontmatterKeyPrefix(cleaned);
    cleaned = addMissingOpeningFrontmatterFence(cleaned);
    cleaned = repairWikilinkListsInFrontmatter(cleaned);
    cleaned = normalizeMalformedWikilinks(cleaned);
    return cleaned;
}
export function normalizeMalformedWikilinks(content) {
    const bom = content.startsWith("\uFEFF") ? "\uFEFF" : "";
    const withoutBom = content.slice(bom.length);
    const frontmatter = withoutBom.match(/^---[ \t]*\r?\n(?:---[ \t]*(?:\r?\n|$)|[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$))/);
    const prefix = `${bom}${frontmatter?.[0] ?? ""}`;
    const body = withoutBom.slice(frontmatter?.[0].length ?? 0);
    if (!body.includes("[[")) return content;
    let fence = null;
    let mathFence = false;
    let htmlCodeFence = false;
    const normalized = body.replace(/.*(?:\r?\n|$)/g, (line)=>{
        const lineContent = line.replace(/\r?\n$/, "");
        const markerMatch = lineContent.match(/^ {0,3}(?:>\s*)*(`{3,}|~{3,})/);
        if (markerMatch) {
            const marker = markerMatch[1][0];
            const length = markerMatch[1].length;
            if (!fence) fence = {
                marker,
                length
            };
            else if (marker === fence.marker && length >= fence.length && lineContent.slice(markerMatch[0].length).trim() === "") fence = null;
            return line;
        }
        if (fence) return line;
        const trimmed = lineContent.trim();
        if (trimmed === "$$") {
            mathFence = !mathFence;
            return line;
        }
        if (mathFence) return line;
        if (/<(?:pre|code)\b/i.test(lineContent)) htmlCodeFence = true;
        if (htmlCodeFence) {
            if (/<\/(?:pre|code)>/i.test(lineContent)) htmlCodeFence = false;
            return line;
        }
        const indented = /^(?: {4}|\t)/.test(lineContent);
        const nestedList = /^(?: {4}|\t)(?:[-+*]|\d+[.)])\s+/.test(lineContent);
        if (indented && !nestedList) return line;
        return normalizeMalformedLinksOutsideInlineCode(line);
    });
    return `${prefix}${normalized}`;
}
function normalizeMalformedLinksOutsideInlineCode(text) {
    let output = "";
    let cursor = 0;
    while(cursor < text.length){
        const opening = text.indexOf("`", cursor);
        if (opening < 0) return output + normalizeMalformedLinkSegment(text.slice(cursor));
        output += normalizeMalformedLinkSegment(text.slice(cursor, opening));
        let runEnd = opening + 1;
        while(text[runEnd] === "`")runEnd++;
        const delimiter = text.slice(opening, runEnd);
        const closing = text.indexOf(delimiter, runEnd);
        if (closing < 0) {
            output += normalizeMalformedLinkSegment(text.slice(opening, runEnd));
            cursor = runEnd;
            continue;
        }
        output += text.slice(opening, closing + delimiter.length);
        cursor = closing + delimiter.length;
    }
    return output;
}
function normalizeMalformedLinkSegment(segment) {
    const citationPattern = /\[\[(\d+\](?:\s*,\s*\[\d+\])*)\]/g;
    let normalized = segment.replace(citationPattern, (match, citations, offset)=>{
        if (offset > 0 && (segment[offset - 1] === "!" || segment[offset - 1] === "[")) {
            return match;
        }
        if (segment[offset + match.length] === "(") return match;
        const numbers = citations.match(/\d+/g) ?? [];
        if (numbers.some((value)=>value.length > 3)) return match;
        return `[${citations}`;
    });
    if (normalized.includes("](")) return normalized;
    return normalized.replace(/\[\[([^\]|\n]+)\|([^\]\n]+)\](?!\])/g, (match, target, alias, offset)=>{
        if (offset > 0 && normalized[offset - 1] === "!") return match;
        return `[[${target}|${alias}]]`;
    });
}
function stripOuterCodeFence(content) {
    const open = content.match(/^(?:\uFEFF)?(?:[ \t]*\r?\n)*[ \t]*```(?:yaml|md|markdown)?[ \t]*\r?\n/i);
    if (!open) return content;
    const afterOpen = content.slice(open[0].length);
    const close = afterOpen.match(/\r?\n[ \t]*```[ \t]*\r?\n?\s*$/);
    if (close) return afterOpen.slice(0, close.index);
    const frontmatterOnly = afterOpen.match(/^(---[ \t]*\r?\n[\s\S]*?^---[ \t]*\r?\n)[ \t]*```[ \t]*(?:\r?\n|$)/m);
    if (!frontmatterOnly) return content;
    return frontmatterOnly[1] + afterOpen.slice(frontmatterOnly[0].length);
}
function stripFrontmatterKeyPrefix(content) {
    const m = content.match(/^[ \t]*frontmatter\s*:\s*\r?\n(?=[ \t]*---\s*\r?\n)/);
    if (!m) return content;
    return content.slice(m[0].length);
}
function addMissingOpeningFrontmatterFence(content) {
    if (/^[ \t]*---\s*(\r?\n|$)/.test(content)) return content;
    const lines = content.split(/\r?\n/);
    const firstContentIdx = lines.findIndex((line)=>line.trim().length > 0);
    if (firstContentIdx < 0) return content;
    const first = lines[firstContentIdx].trim();
    if (!/^(type|title|created|updated|tags|related|sources)\s*:/i.test(first)) {
        return content;
    }
    const searchEnd = Math.min(lines.length, firstContentIdx + 30);
    for(let i = firstContentIdx + 1; i < searchEnd; i += 1){
        const trimmed = lines[i].trim();
        if (trimmed === "---") {
            return `---\n${lines.slice(firstContentIdx).join("\n")}`;
        }
        if (/^#{1,6}\s+/.test(trimmed)) break;
    }
    return content;
}
function repairWikilinkListsInFrontmatter(content) {
    const fmRe = /^(---[ \t]*(\r?\n))([\s\S]*?)(\r?\n---[ \t]*(?:\r?\n|$))/;
    const m = content.match(fmRe);
    if (!m) return content;
    const repairedPayload = m[3].split(/\r?\n/).map((line)=>{
        const lm = line.match(/^(\s*[A-Za-z_][\w-]*\s*:\s*)(\[\[[^\]]+\]\](?:\s*,\s*\[\[[^\]]+\]\])+)\s*$/);
        if (!lm) return line;
        const items = lm[2].split(",").map((s)=>s.trim()).filter(Boolean).map((s)=>`"${s}"`).join(", ");
        return `${lm[1]}[${items}]`;
    }).join(m[2]);
    return m[1] + repairedPayload + m[4] + content.slice(m[0].length);
}
