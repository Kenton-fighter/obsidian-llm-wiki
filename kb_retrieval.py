"""Read-only retrieval for Agent Skills. All excerpts come from the current vault."""
import re
import sys
from collections import defaultdict

from kb_tools import (TEXT_EXT, as_list, collect, hash_matches, links_in, need_wiki,
                      rank_pages, read, split_fm)


def reading_copies(root):
    output = root / "outputs" / "转换"
    copies = {}
    for path in output.glob("*/文件/raw/**/阅读稿.md"):
        if not path.is_file() or output not in path.resolve().parents:
            continue
        key = "/".join(path.parent.relative_to(output).parts[2:])
        if key not in copies or path.stat().st_mtime_ns > copies[key].stat().st_mtime_ns:
            copies[key] = path
    return copies


def raw_text(path, name, copies):
    location = path
    if path.suffix.lower() not in TEXT_EXT:
        from convert_to_md import SUPPORTED, file_hash
        if path.suffix.lower() not in SUPPORTED:
            return None
        location = copies.get(name)
        if not location:
            raise ValueError("缺少转换阅读稿")
        digest = file_hash(path)
        side = path.with_name(path.name + ".meta.md")
        if side.exists() and split_fm(read(side))[0].get("sha256") != digest:
            raise ValueError("原件哈希变化")
    fm, body, header = split_fm(location.read_bytes().decode("utf-8-sig"))
    if location != path and (fm.get("source_file_sha256") != digest
                             or fm.get("converted_from") != name
                             or fm.get("review_status") != "完成" or not fm.get("sha256")):
        raise ValueError("阅读稿待复核或与原件不符")
    if "sha256" in fm and not hash_matches(fm["sha256"], body):
        raise ValueError("正文哈希变化")
    offset = header.group().count("\n") if header else 0
    return location, body, offset, "sha256" in fm


def terms_for(words):
    phrases = {w.strip().casefold().rstrip("？?。！!") for w in words} - {""}
    tokens = set()
    for phrase in phrases:
        for run in re.findall(r"[\u3400-\u9fff]+|[a-z]{2,}", phrase):
            if run.isascii():
                if run not in {"is", "of", "the", "what", "how", "to", "in", "and"}:
                    tokens.add(run)
            else:
                tokens.update(run[i:i+2] for i in range(len(run)-1))
    numbers = set(re.findall(r"\d+", " ".join(words)))
    return phrases, tokens, numbers


def passages(body):
    """Keep line numbers and heading paths. Tables and code blocks are indivisible."""
    lines = body.splitlines()
    if body.strip() and len(body) <= 1200:
        yield 0, len(lines), "", "\n".join(lines)
        return
    headings = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        start = i
        i += 1
        if not line.strip():
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        fence = re.match(r"^\s*(\x60{3,}|~{3,})", line)
        if heading:
            level = len(heading[1])
            headings = {k: v for k, v in headings.items() if k < level}
            headings[level] = heading[2]
        elif fence:
            while i < len(lines):
                i += 1
                if lines[i-1].strip().startswith(fence[1]):
                    break
        elif "|" in line and i < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}.*\|", lines[i]):
            while i < len(lines) and "|" in lines[i]:
                i += 1
        else:
            if len(line) > 1200:
                # Keep overlap for phrases crossing a long OCR line's boundary.
                for pos in range(0, len(line), 1000):
                    section = " > ".join(headings.values())
                    yield start, i, section, line[pos:pos+1200]
                    if pos + 1200 >= len(line):
                        break
                continue
            size = len(line)
            while i < len(lines) and lines[i].strip() and i - start < 10:
                if re.match(r"^\s*(?:#|\||~{3}|\x60{3})", lines[i]) or "|" in lines[i]:
                    break
                size += len(lines[i]) + 1
                if size > 1200:
                    break
                i += 1
        yield start, i, " > ".join(headings.values()), "\n".join(lines[start:i])


def best_passage(body, metadata, terms, legacy_rank=0):
    phrases, tokens, numbers = terms
    best = None
    for start, end, heading, text in passages(body):
        folded = text.casefold()
        content = metadata + "\n" + folded
        if numbers and not numbers.issubset(re.findall(r"\d+", content)):
            continue
        exact = sum(term in folded for term in phrases)
        title = sum(term in metadata for term in phrases)
        partial = sum(token in content for token in tokens)
        if not (legacy_rank or exact or title or partial >= max(2, (len(tokens)+3)//4)):
            continue
        score = (bool(exact or title), title + exact, bool(legacy_rank),
                 -legacy_rank, partial, sum(token in metadata for token in tokens),
                 sum(token in folded for token in tokens))
        if best is None or score > best[0]:
            best = score, start, end, heading, text
    return best


def relations(pages, root):
    names = defaultdict(list)
    related = defaultdict(set)
    statuses = defaultdict(list)
    for path, (fm, _, _) in pages.items():
        names[path.stem.lower()].append(path)
        if fm.get("type") == "source":
            info = " ".join(f"{k}={fm[k]}" for k in
                            ("source_status", "effective", "expires", "supersedes") if fm.get(k))
            if info:
                for ref in as_list(fm.get("sources")):
                    statuses[ref.replace("\\", "/")].append(f"{path.stem} {info}")
    for path, (fm, body, _) in pages.items():
        links = links_in(body) + [s.lower() for s in as_list(fm.get("supersedes"))]
        for link in links:
            if len(names[link]) == 1:
                target = names[link][0]
                related[path].add(target)
                related[target].add(path)
        for ref in as_list(fm.get("sources")):
            related[root / ref.replace("\\", "/")].add(path)
    return related, statuses


def retrieve(root, words, raw_only=False, limit=10, budget=8000):
    pages = {} if raw_only else collect(need_wiki(root))[0]
    related, statuses = relations(pages, root)
    ranks = {row[1]: i for i, row in enumerate(rank_pages(pages, words), 1)}
    terms = terms_for(words)
    hits = []
    copies = reading_copies(root)
    raw = root / "raw"
    available = set()
    for path in sorted(raw.rglob("*")):
        if (not path.is_file() or path.name.endswith(".meta.md") or raw not in path.resolve().parents
                or any(part.startswith(".") for part in path.relative_to(raw).parts)):
            continue
        name = path.relative_to(root).as_posix()
        try:
            source = raw_text(path, name, copies)
        except (OSError, ValueError) as exc:
            print(f"[跳过] {name} · {exc}", file=sys.stderr)
            continue
        if not source:
            continue
        location, body, offset, stamped = source
        available.add(name)
        hit = best_passage(body, path.stem.casefold(), terms)
        if hit:
            label = "原文" if path == location else "阅读稿"
            notes = []
            if path != location:
                notes.append("行号对应 " + location.relative_to(root).as_posix() + "，引用前核对原件")
            if not stamped:
                notes.append("未登记正文哈希")
            if not raw_only:
                notes.extend(statuses[name] or ["来源效力未登记"])
            hits.append((hit, path, offset, label, notes))
    for path, (fm, body, text) in pages.items():
        meta = [path.stem, fm.get("title", ""), *as_list(fm.get("aliases"))]
        hit = best_passage(body, "\n".join(meta).casefold(), terms, ranks.get(path, 0))
        if not hit:
            continue
        notes = []
        if fm.get("contested", "").lower() == "true" or as_list(fm.get("contradictions")):
            notes.append("存在争议，需核对")
        if fm.get("confidence", "").lower() == "low":
            notes.append("低可信度")
        for ref in as_list(fm.get("sources")):
            ref = ref.replace("\\", "/")
            notes.append("来源 " + ref + ("" if ref in available else "（原件待核）"))
            notes.extend(statuses[ref] or ["来源效力未登记"])
            related[path].update(related[root / ref])
        hits.append((hit, path, text.count("\n") - body.count("\n"), "知识页", notes))
    if not hits:
        return "没有找到匹配的资料。"
    blocks = []
    remaining = budget
    hits.sort(key=lambda row: row[0][0], reverse=True)
    for (_, start, end, heading, text), path, offset, label, notes in hits[:limit]:
        name = path.relative_to(root).as_posix()
        header = f"[{len(blocks)+1}] {label} · {name} · L{start+1+offset}–{end+offset}"
        if heading:
            notes.append("章节 " + heading)
        neighbors = sorted(related[path] - {path})
        block = "\n".join([header, *dict.fromkeys(notes), text])
        if neighbors:
            hint = "\n关联线索 " + "、".join(p.relative_to(root).as_posix() for p in neighbors[:3])
            if len(block) + len(hint) <= remaining:
                block += hint
        if len(block) > remaining:
            block = header + "\n【超出剩余预算，按行号核对原文和版本】"
        if len(block) > remaining:
            break
        blocks.append(block)
        remaining -= len(block) + 2
    return "\n\n".join(blocks) or "有命中，请增大 --context-chars 查看定位。"
