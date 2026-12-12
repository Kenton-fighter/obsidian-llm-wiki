"""Derive review candidates from the vault. Only explicit actions update Markdown."""
import hashlib
import os
import re
import tempfile
from collections import defaultdict, deque
from datetime import date
from pathlib import Path

from kb_tools import (TEXT_EXT, TYPES, as_list, collect, hash_matches, links_in,
                      need_wiki, parse_date, read, sha_text, split_fm)


def domain_checks(root, pages):
    schema = root / "wiki/SCHEMA.md"
    if not schema.exists():
        return
    enabled = as_list(split_fm(read(schema))[0].get("domains"))
    for name in dict.fromkeys(enabled):
        if not re.fullmatch(r"[\w-]+", name):
            raise ValueError(f"无效领域目录名 {name}")
        path = root / "domains" / name / "DOMAIN.md"
        if not path.is_file() or root / "domains" not in path.resolve().parents:
            raise ValueError(f"无法读取领域定义 domains/{name}/DOMAIN.md")
        config = split_fm(read(path))[0]
        types = set(as_list(config.get("page_types")))
        fields = as_list(config.get("required_fields"))
        if not types or not types <= TYPES or not fields:
            raise ValueError(f"{name} 需配置有效的 page_types 和 required_fields")
        for page, (fm, _, _) in pages.items():
            if fm.get("type") in types:
                missing = [key for key in fields if not as_list(fm.get(key))]
                if missing:
                    yield page, f"领域 {name} 缺少 {'、'.join(missing)}"


def archived_sources(wiki):
    for path in sorted((wiki / "_archive").rglob("*.md")):
        if wiki not in path.resolve().parents:
            continue
        text = read(path)
        fm, body, _ = split_fm(text)
        if fm.get("type") == "source":
            yield path, (fm, body, text)


def source_state(root, ref):
    path = root / ref
    if not ref.startswith("raw/") or (root / "raw") not in path.resolve().parents or not path.is_file():
        return "缺失或路径异常", "missing"
    if path.suffix.lower() in TEXT_EXT:
        text = path.read_bytes().decode("utf-8-sig")
        fm, body, _ = split_fm(text)
        digest = sha_text(text)
        if not fm.get("sha256"):
            return "未登记哈希", digest
        changed = not hash_matches(fm["sha256"], body)
    else:
        digest_hash = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest_hash.update(block)
        digest = digest_hash.hexdigest()
        meta = path.with_name(path.name + ".meta.md")
        if not meta.is_file():
            return "未登记哈希", digest
        changed = split_fm(meta.read_bytes().decode("utf-8-sig"))[0].get("sha256") != digest
    return ("哈希变化" if changed else ""), digest


def affected_pages(direct, inbound, excluded):
    """Display one shortest route, but include every upstream branch in the snapshot."""
    routes = {p: (p,) for p in sorted(direct)}
    parents = defaultdict(set)
    queue = deque(routes)
    while queue:
        target = queue.popleft()
        for other in sorted(inbound[target.stem.lower()] - excluded):
            parents[other].add(target)
            if other not in routes:
                routes[other] = (*routes[target], other)
                queue.append(other)
    for target, chain in routes.items():
        dependencies = set()
        todo = [target]
        while todo:
            node = todo.pop()
            if node not in dependencies:
                dependencies.add(node)
                todo.extend(parents[node])
        yield chain, sorted(dependencies.difference(chain))


def findings(root, wiki, pages, unreadable=None):
    records = {**dict(archived_sources(wiki)), **pages}
    by_name = defaultdict(list)
    refs = {}
    states = {}
    if unreadable is None:
        unreadable = set()
    inbound = defaultdict(set)
    for path, (fm, body, _) in records.items():
        if fm.get("type") == "source":
            by_name[path.stem].append(path)
        refs[path] = [s.replace("\\", "/") for s in as_list(fm.get("sources"))]
        if path in pages:
            for link in links_in(body):
                inbound[link].add(path)

    def label(path):
        return path.relative_to(root).as_posix()

    def state(ref):
        if ref not in states:
            try:
                states[ref] = source_state(root, ref)
            except (OSError, UnicodeError):
                unreadable.add(ref)
                states[ref] = ("无法读取", "unreadable")
        return states[ref]

    def item(message, *paths):
        parts = [message]
        for path in paths:
            parts.append(sha_text(records[path][2]))
            for ref in refs[path]:
                parts.append(state(ref)[1])
        return sha_text("\n".join(parts))[:16], message

    for path, issue in domain_checks(root, pages):
        yield item(f"{issue} · {label(path)}", path)
    for path, (fm, _, _) in pages.items():
        if fm.get("contested", "").lower() == "true" or as_list(fm.get("contradictions")):
            yield item(f"争议 · {label(path)} · 核实冲突依据", path)
        if fm.get("confidence") == "low":
            yield item(f"低可信度 · {label(path)} · 核对支持依据", path)
        for field in ("review_due", "last_reviewed"):
            due = fm.get(field)
            if not due:
                continue
            try:
                deadline = parse_date(due)
            except ValueError:
                yield item(f"复核日期无效 · {label(path)} · {field}={due}", path)
            else:
                if field == "review_due" and deadline <= date.today():
                    yield item(f"到期复核 · {label(path)} · {due}", path)
        for ref in refs[path]:
            issue, _ = state(ref)
            if issue:
                yield item(f"原件{issue} · {ref} → {label(path)}", path)
    # Follow historical edges from live sources without inferring transitive replacement.
    queue = deque(p for p in pages if records[p][0].get("type") == "source")
    seen = set()
    while queue:
        path = queue.popleft()
        if path in seen:
            continue
        seen.add(path)
        fm = records[path][0]
        for old_name in as_list(fm.get("supersedes")):
            if len(by_name[old_name]) != 1:
                raise ValueError(f"前版来源页缺失或重名：{old_name}")
            old = by_name[old_name][0]
            if old not in pages:
                queue.append(old)
            versions = (f"{label(old)} → {label(path)}（{fm.get('source_status', 'unknown')}）"
                        f" · 原件 {'、'.join(refs[old])} → {'、'.join(refs[path])}")
            yield item("换版核对 · " + versions, old, path)
            direct = {p for p in pages if p not in (old, path) and
                      (set(refs[p]).intersection(refs[old]) or p in inbound[old_name.lower()])}
            for chain, extra in affected_pages(direct, inbound, {old, path}):
                kind = "直接引用" if len(chain) == 1 else "间接引用"
                route = " → ".join(map(label, chain))
                yield item(f"{kind} · {route} · {versions}", old, path, *chain, *extra)
    for ref in sorted(unreadable):
        if not any(ref in refs[p] for p in pages):
            yield item(f"原件无法读取 · {ref} · 历史来源")


TASK = re.compile(r"^- \[([ xX])\] (.*?) <!-- kb-review:([a-f0-9]{16}) -->$")


def review(root, args):
    wiki = need_wiki(root)
    path = wiki / "_meta/review.md"
    if wiki not in path.resolve().parents or path.is_symlink():
        raise ValueError("复核清单应位于当前 wiki/_meta 内")
    unreadable = set()
    current = dict(findings(root, wiki, collect(wiki)[0], unreadable))
    if unreadable:
        warning = "扫描不完整，原件无法读取，暂不更新清单：" + "、".join(sorted(unreadable))
        if args.sync or args.resolve:
            raise ValueError(warning)
        print(warning)
    original = path.read_bytes() if path.exists() else b""
    lines = original.decode("utf-8").splitlines()
    registered = {}
    for i, line in enumerate(lines):
        match = TASK.fullmatch(line)
        if match:
            checked, message, key = match.groups()
            if key in registered:
                raise ValueError(f"清单编号重复：{key}")
            registered[key] = (i, checked != " ")
    if args.resolve:
        if not args.note or not args.note.strip() or len(args.note.splitlines()) != 1:
            raise ValueError("请用 --note 写一行处理决定和依据")
        if args.resolve not in current or args.resolve not in registered:
            raise ValueError("编号未登记或依据已变化，请先 review --sync")
        i, closed = registered[args.resolve]
        if closed:
            raise ValueError("该项已处理")
        lines[i] = lines[i].replace("[ ]", "[x]", 1)
        lines.insert(i+1, f"  - {date.today()} {args.note.strip()}")
    elif args.sync:
        changed = False
        for key, (i, closed) in registered.items():
            if key not in current and not closed:
                lines[i] = lines[i].replace("- [ ] ", "- [x] 旧快照已失效 · ", 1).replace("kb-review:", "kb-history:")
                changed = True
        additions = [f"- [ ] {msg} <!-- kb-review:{key} -->" for key, msg in current.items()
                     if key not in registered]
        if not changed and not additions:
            print("复核清单已同步")
            return
        if additions:
            if not lines:
                lines.append("# 知识库复核清单")
            lines.extend(["", f"## {date.today()} 新增", "", *additions])
    else:
        for key, msg in current.items():
            closed = registered.get(key, (None, False))[1]
            print(f"[{'x' if closed else ' '}] {key} {msg}")
        print(f"当前候选 {len(current)} 项，待核 {sum(not registered.get(k, (None, False))[1] for k in current)} 项")
        return
    path.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
        if (path.read_bytes() if path.exists() else b"") != original:
            raise ValueError("清单已被修改，请重新读取")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    print("已更新 wiki/_meta/review.md")
