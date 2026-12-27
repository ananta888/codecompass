"""Reproducible, bounded-memory dewiki graph packs from current revisions."""

import argparse
import bz2
import gzip
import hashlib
import html
import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlparse

LICENSE = "CC BY-SA 4.0"
PREFIX = "https://de.wikipedia.org/w/index.php?oldid="
CATEGORY = re.compile(r"\[\[\s*(?:Kategorie|Category)\s*:\s*([^\]|\n]+)", re.I)
LINK = re.compile(r"\[\[([^\[\]\n]+)\]\]")
HEADING = re.compile(r"^\s*(={2,6})\s*(.*?)\s*\1\s*$", re.M)
HIDDEN = re.compile(
    r"<!--.*?-->|<(ref|nowiki|gallery|syntaxhighlight|source|pre)\b[^>]*?(?:/>|>.*?</\1\s*>)", re.I | re.S
)
SKIP = {"Literatur", "Weblinks", "Einzelnachweise", "Anmerkungen", "Quellen", "Siehe auch"}
MAX_SHARD = 4 * 1024 * 1024


def normalized(text):
    text = " ".join(unicodedata.normalize("NFC", text).replace("_", " ").split())
    return text[:1].upper() + text[1:]


def target(value):
    return normalized(value.lstrip(":").split("|", 1)[0].split("#", 1)[0])


def category(name):
    return normalized(re.sub("^(Kategorie|Category):", "", name.strip(), flags=re.I))


def categories(row):
    return sorted(
        {category(c) for c in (*row.get("categories", []), *CATEGORY.findall(HIDDEN.sub("", row.get("text", "")))) if c}
    )


def redirect(row):
    if row.get("redirect"):
        return target(row["redirect"])
    m = re.match(r"\s*#(?:WEITERLEITUNG|REDIRECT)\s*\[\[([^\]]+)", row.get("text", ""), re.I)
    return target(m[1]) if m else ""


def xml_pages(stream):
    context = ET.iterparse(stream, events=("start", "end"))
    _, root = next(context)
    if root.attrib.get("{http://www.w3.org/XML/1998/namespace}lang", "de") != "de":
        raise ValueError("Expected dewiki XML")
    for event, page in context:
        if event != "end":
            continue
        page.tag = page.tag.rsplit("}", 1)[-1]
        if page.tag == "siteinfo":
            if page.findtext("dbname", "dewiki") != "dewiki":
                raise ValueError("Expected dewiki dump")
            root.clear()
        if page.tag != "page":
            continue
        ns = page.findtext("ns")
        if ns in (None, "0", "14"):
            revisions = page.findall("revision")
            if len(revisions) > 1:
                raise ValueError("Use mediawiki_content_current, not revision history")
            if revisions:
                rev = revisions[0]
                node = rev.find("text")
                if node is None:
                    node = rev.find(".//text")
                red = page.find("redirect")
                yield {
                    "title": page.findtext("title"),
                    "ns": ns,
                    "revision": rev.findtext("id"),
                    "redirect": red.get("title") if red is not None else "",
                    "text": (node.text or "") if node is not None else "",
                }
        root.clear()


@contextmanager
def input_stream(path):
    if path.suffix == ".7z":
        seven = shutil.which("7zz") or shutil.which("7z")
        if not seven:
            raise RuntimeError("Install 7zz to read .7z or use the XML/BZ2 version")
        with subprocess.Popen(
            [seven, "x", "-so", "--", str(path.resolve())], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE
        ) as process:
            try:
                yield process.stdout
            finally:
                process.stdout.close()
            if process.wait():
                raise RuntimeError(f"7zip failed for {path.name}")
    else:
        opener = {".bz2": bz2.open, ".gz": gzip.open}.get(path.suffix, open)
        with opener(path, "rb") as stream:
            yield stream


def rows(paths):
    for path in paths:
        with input_stream(path) as stream:
            if ".jsonl" in path.suffixes or ".ndjson" in path.suffixes:
                records = (json.loads(line) for line in stream if line.strip())
            else:
                records = xml_pages(stream)
            for row in records:
                title = normalized(row["title"])
                ns = row.get("ns")
                if not title or ns not in (0, 14, "0", "14", None):
                    continue
                is_cat = ns in (14, "14") or title.startswith(("Kategorie:", "Category:"))
                if not is_cat and ns is None and ":" in title:
                    continue
                yield title, is_cat, row


def clean(text):
    def label(match):
        term = match[1]
        return "" if ":" in term.split("|", 1)[0] else term.split("|")[-1]

    # Preserve TeX braces and inequalities even when they resemble templates or tags.
    formulae = []

    def math_token(match):
        formulae.append(match[1])
        return f"\x00{len(formulae) - 1}\x00"

    text = re.sub(r"<math\b[^>]*>(.*?)</math\s*>", math_token, text.replace("\x00", ""), flags=re.S | re.I)
    text = LINK.sub(label, HIDDEN.sub(" ", text))
    # Do not expand or evaluate templates, external links or markup.
    for _ in range(8):
        text, n = re.subn(r"\{\{(?:[^{}]|\{(?!\{)|\}(?!\}))*\}\}", " ", text)
        if not n:
            break
    text = re.sub(r"<[A-Za-z/!][^<>\n]*>|\[https?://\S+|'{2,}|^\s*[*#:;]+", " ", text, flags=re.M)
    text = re.sub(r"\x00([0-9]+)\x00", lambda m: formulae[int(m[1])], text)
    return " ".join(html.unescape(text).split())


def sections(row, limit):
    if row.get("sections"):
        source = ((s.get("heading") or "Einleitung", s["text"]) for s in row["sections"])
    else:
        bits = HEADING.split(HIDDEN.sub(" ", row.get("text", "")))
        source = iter([("Einleitung", bits[0]), *zip(bits[2::3], bits[3::3])])
    for name, value in source:
        heading = clean(name)[:160] or "Einleitung"
        if heading in SKIP:
            continue
        text = clean(value)
        while text:
            end = len(text)
            if end > limit:
                end = text.rfind(". ", limit // 2, limit) + 1 or text.rfind(" ", limit // 2, limit)
                if end <= 0:
                    end = limit
            yield {"heading": heading, "text": text[:end]}
            text = text[end:].lstrip()


def revision(row):
    url = urlparse(row.get("url") or "")
    oldid = parse_qs(url.query).get("oldid", [""])[0] if url.hostname == "de.wikipedia.org" else ""
    rev = str(row.get("revision") or row.get("revid") or oldid)
    if url.hostname and url.hostname != "de.wikipedia.org":
        raise ValueError(f"Expected dewiki revision URL for {row['title']}")
    if not re.fullmatch("[1-9][0-9]{0,15}", rev) or oldid and rev != oldid:
        raise ValueError(f"Missing or conflicting dewiki revision for {row['title']}")
    return rev


def resolve(db, title):
    seen = set()
    while title and title not in seen and len(seen) < 32:
        seen.add(title)
        row = db.execute("SELECT dst FROM redirects WHERE src=?", (title,)).fetchone()
        if not row:
            return title
        title = row[0]
    return ""


def article(db, title, row, cats, limit):
    fragments = list(sections(row, limit))
    if not fragments:
        return None
    rev = revision(row)
    text = row.get("text", "") + "\n" + "\n".join(s["text"] for s in row.get("sections", []))
    candidates = dict.fromkeys(target(v) for v in [*row.get("links", []), *LINK.findall(HIDDEN.sub(" ", text))])
    links = dict.fromkeys(resolve(db, x) for x in candidates if x and ":" not in x)
    return dict(
        title=title,
        revision=rev,
        url=PREFIX + rev,
        license=LICENSE,
        attribution=f"Wikipedia-Autorinnen und -Autoren · {title} · gekürzt und aufbereitet",
        categories=[c for c in cats if len(c) < 512],
        links=[x for x in links if x and len(x) < 512 and x != title and ":" not in x],
        sections=fragments,
    )


def initialize(db):
    db.executescript("""
    PRAGMA cache_size=-32768;
    CREATE TABLE redirects(src TEXT PRIMARY KEY,dst TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE tree(parent TEXT,child TEXT,PRIMARY KEY(parent,child)) WITHOUT ROWID;
    CREATE TABLE selected(category TEXT PRIMARY KEY,depth INTEGER) WITHOUT ROWID;
    CREATE TABLE pages(title TEXT PRIMARY KEY,revision INTEGER NOT NULL,data TEXT NOT NULL);
    CREATE TABLE edges(src TEXT,dst TEXT,PRIMARY KEY(src,dst)) WITHOUT ROWID;
    CREATE INDEX inbound ON edges(dst);
    CREATE VIRTUAL TABLE search USING fts5(title,heading,body,tokenize='unicode61 remove_diacritics 2');
    """)


def discover(db, paths, roots, exclude, max_depth):
    for i, (title, is_cat, row) in enumerate(rows(paths)):
        if is_cat:
            db.executemany("INSERT OR IGNORE INTO tree VALUES(?,?)", ((c, category(title)) for c in categories(row)))
        elif dest := redirect(row):
            db.execute("INSERT OR REPLACE INTO redirects VALUES(?,?)", (title, dest))
        if i % 50000 == 0:
            db.commit()
    frontier = {category(r) for r in roots}
    blocked = {category(c) for c in exclude}
    chosen = set()
    for depth in range(max_depth + 1):
        frontier -= chosen | blocked
        if not frontier:
            break
        chosen.update(frontier)
        db.executemany("INSERT INTO selected VALUES(?,?)", ((c, depth) for c in frontier))
        frontier = {v for c in frontier for (v,) in db.execute("SELECT child FROM tree WHERE parent=?", (c,))}
    db.commit()
    return chosen


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def build(db, paths, *, roots=("Mathematik",), exclude=(), depth=10, limit=900, all_pages=False, discovery_paths=None):
    initialize(db)
    selected = discover(db, paths if discovery_paths is None else discovery_paths, roots, exclude, depth)
    stats = Counter(categories=0 if all_pages else len(selected))
    seen_categories = set()
    written = 0
    for title, is_cat, row in rows(paths):
        if is_cat or redirect(row):
            continue
        stats["read"] += 1
        cats = categories(row)
        if not all_pages and selected.isdisjoint(cats):
            continue
        page = article(db, title, row, cats, limit)
        if not page:
            stats["empty"] += 1
            continue
        db.execute(
            """INSERT INTO pages VALUES(?,?,?) ON CONFLICT(title) DO UPDATE
            SET revision=excluded.revision,data=excluded.data WHERE excluded.revision>pages.revision""",
            (title, int(page["revision"]), compact(page)),
        )
        written += 1
        if written % 2000 == 0:
            db.commit()
    db.commit()
    for title, data in db.execute("SELECT title,data FROM pages"):
        obj = json.loads(data)
        if all_pages:
            seen_categories.update(obj["categories"])
        db.executemany("INSERT INTO edges SELECT ?,title FROM pages WHERE title=?", ((title, t) for t in obj["links"]))
        db.executemany("INSERT INTO search VALUES(?,?,?)", ((title, s["heading"], s["text"]) for s in obj["sections"]))
        stats["count"] += 1
        stats["sections"] += len(obj["sections"])
        if stats["count"] % 2000 == 0:
            db.commit()
    db.commit()
    if all_pages:
        stats["categories"] = len(seen_categories)
    stats["edges"] = db.execute("SELECT count(*) FROM edges").fetchone()[0]
    if not stats["count"]:
        raise ValueError("No matching articles. Include category pages or explicitly use --all for curated input.")
    return dict(stats)


def export(db, directory, stats, shard_size, snapshot):
    directory.mkdir(exist_ok=True, parents=True)
    if (directory / "manifest.json").exists():
        raise FileExistsError("Choose a fresh snapshot directory")
    manifest = {
        "version": 1,
        "snapshot": snapshot,
        "titles": {},
        "shards": [],
        "license": LICENSE,
        "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
        **stats,
    }
    parts = []
    length = 0

    def flush():
        data = b'{"version":1,"articles":[' + b",".join(parts) + b"]}"
        name = f"part-{len(manifest['shards']):05}.json"
        (directory / name).write_bytes(data)
        manifest["shards"].append(dict(file=name, count=len(parts), sha256=hashlib.sha256(data).hexdigest()))
        parts.clear()

    for title, data in db.execute("SELECT title,data FROM pages ORDER BY title"):
        item = data.encode()
        if len(item) > 19 * 1024 * 1024:
            raise ValueError("Single article exceeds browser limit")
        if parts and (len(parts) >= shard_size or length + len(item) + 32 > MAX_SHARD):
            flush()
            length = 0
        manifest["titles"][title] = len(manifest["shards"])
        parts.append(item)
        length += len(item) + 1
    if parts:
        flush()
    (directory / "manifest.json").write_text(compact(manifest), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--database", type=Path, help="New SQLite file outside the public directory")
    parser.add_argument("--all", action="store_true", help="Include every article of a curated subset")
    parser.add_argument("--root", action="append")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--depth", type=int, default=10)
    parser.add_argument("--snapshot", default="")
    parser.add_argument("--chunk", type=int, default=900)
    parser.add_argument("--shard-size", type=int, default=500)
    args = parser.parse_args()
    if args.depth < 0 or not 100 <= args.chunk <= 1200 or args.shard_size < 1:
        parser.error("Invalid depth, chunk or shard size")
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("--output must be empty")
    if args.database and (args.database.exists() or args.output.resolve() in args.database.resolve().parents):
        parser.error("--database must be a new file outside --output")
    with tempfile.TemporaryDirectory() as work:
        db = sqlite3.connect(args.database or Path(work) / "wiki.db")
        try:
            stats = build(
                db,
                args.input,
                roots=args.root or ["Mathematik"],
                exclude=args.exclude,
                depth=args.depth,
                all_pages=args.all,
                limit=args.chunk,
            )
            manifest = export(db, args.output, stats, args.shard_size, args.snapshot)
            print(compact({**stats, "shards": len(manifest["shards"])}))
        finally:
            db.close()


if __name__ == "__main__":
    main()
