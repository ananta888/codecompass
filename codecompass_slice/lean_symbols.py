"""Static Lean navigation. No elaboration, execution or external dependencies."""

import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from .records import _graph_edge_record, file_node_id

_DECL = re.compile(
    r"^(?:@\[[^]]*\]\s+|(?:private|protected|noncomputable|local|public|unsafe)\s+)*"
    r"(lemma|theorem|def|abbrev|structure|class|inductive|axiom)\s+([\w'.]+)"
)
_TOKEN = re.compile(r"[\w']+(?:\.[\w']+)*")
_BOUNDARY = re.compile(r"^(end|namespace|section|open|instance|variable|attribute|example)\b")


def _lines(source: str) -> Iterator[tuple[int, str]]:
    """Remove nested comments and strings while preserving source locations."""
    depth = 0
    quoted = False
    for number, line in enumerate(source.splitlines(), 1):
        out = []
        i = 0
        while i < len(line):
            pair = line[i:i + 2]
            if quoted:
                if line[i] == "\\":
                    i += 2
                    continue
                quoted = line[i] != '"'
            elif pair == "/-":
                depth += 1
                out.append(" ")
                i += 2
                continue
            elif depth:
                if pair == "-/":
                    depth -= 1
                    i += 2
                    continue
            elif pair == "--":
                break
            elif line[i] == '"':
                quoted = True
                out.append(" ")
            else:
                out.append(line[i])
            i += 1
        text = "".join(out).strip()
        if text:
            yield number, text


@dataclass
class _Symbol:
    path: str
    line: int
    kind: str
    name: str
    signature: str
    tokens: set[str] = field(default_factory=set)

    @property
    def key(self) -> str:
        return f"lean:{self.path}:{self.line}::{self.name}"

    def records(self) -> Iterator[dict[str, Any]]:
        yield {"_provenance": {"output_kind": "graph_nodes"}, "id": self.key,
               "record_id": self.key, "kind": self.kind, "name": self.name,
               "file": self.path, "content": self.signature}
        yield {"_provenance": {"output_kind": "semantic_nodes"}, "id": self.key,
               "kind": "code_symbol", "semantic_kind": self.kind, "language": "lean",
               "symbol": self.name, "file": self.path,
               "provenance": {"line_start": self.line, "line_end": self.line}}
        yield _graph_edge_record(file_node_id(self.path), self.key, "contains", 1.0)


def lean_records(sources: dict[str, str]) -> list[dict[str, Any]]:
    """Emit structural imports, searchable symbols and conservative lexical links."""
    return link_lean_modules({path: parse_lean_module(path, source) for path, source in sources.items()})


@dataclass
class LeanModule:
    imports: list[str]
    symbols: list[_Symbol]


def parse_lean_module(path: str, source: str) -> LeanModule:
    """Record unresolved module names and tokens, independent of the current file set."""
    imports: set[str] = set()
    symbols: list[_Symbol] = []
    current = None
    for line, text in _lines(source):
        if match := re.match(r"^(?:public\s+)?import\s+(.+)", text):
            imports.update(match[1].split())
            continue
        if decl := _DECL.match(text):
            current = _Symbol(path, line, decl[1], decl[2], text[:300])
            symbols.append(current)
            text = text[decl.end():]
        elif _BOUNDARY.match(text):
            current = None
        if current:
            for token in _TOKEN.findall(text):
                current.tokens.add(token)
                # In D.some_lemma.elim, the proof is an intermediate field.
                fields = token.split(".")
                for i, field_name in enumerate(fields[1:-1], 1):
                    if len(field_name) >= 5:
                        current.tokens.add(".".join(fields[:i+1]))
    return LeanModule(sorted(imports), symbols)


def link_lean_modules(sources: dict[str, LeanModule]) -> list[dict[str, Any]]:
    """Re-evaluate visibility, imports, and ambiguous references on the complete snapshot."""
    modules = defaultdict(list)
    for path in sorted(sources):
        parts = path[:-5].split("/")
        for start in range(len(parts)):
            modules[".".join(parts[start:])].append(path)

    imports = defaultdict(set)
    names = defaultdict(list)
    symbols = []
    records = []
    for path, source in sorted(sources.items()):
        for module in source.imports:
            matches = modules.get(module, [])
            if len(matches) == 1 and matches[0] != path:
                imports[path].add(matches[0])
        for current in source.symbols:
            names[current.name.split(".")[-1]].append(current)
            symbols.append(current)
            records.extend(current.records())
        for target in sorted(imports[path]):
            records.append(_graph_edge_record(file_node_id(path), file_node_id(target),
                                              "imports", 1.0))

    # Process one import closure at a time, including unfinished cyclic projects.
    visible = set()
    previous = None
    for symbol in symbols:
        if symbol.path != previous:
            previous = symbol.path
            visible = {symbol.path}
            stack = [symbol.path]
            while stack:
                for target in imports[stack.pop()] - visible:
                    visible.add(target)
                    stack.append(target)
        targets = set()
        for token in symbol.tokens:
            short = token.split(".")[-1]
            if len(short) < 5 and "." not in token:
                continue
            candidates = [s for s in names.get(short, ()) if s.path in visible
                          and (s.path != symbol.path or s.line <= symbol.line)]
            exact = [s for s in candidates if s.name == token] if "." in token else []
            hits = exact or candidates
            if len(hits) == 1 and hits[0] is not symbol:
                targets.add(hits[0].key)
        for key in sorted(targets):
            records.append(_graph_edge_record(symbol.key, key, "references", 0.6, heuristic=True))
    return records
