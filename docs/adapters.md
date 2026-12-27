# CodeCompass language adapters

The optional adapters parse JavaScript, JSX, TypeScript, TSX, Java, Go, C and C++ source into symbol and import records. The Python and Lean pipelines remain usable without these dependencies.

## Installation and verification

Run the following commands in the repository root with Python 3.11 or later. A virtual environment is recommended.

```bash
python -m pip install -e '.[adapters]'
python -m unittest -v tests.test_adapters
```

The extra pins the Tree-sitter runtime and six grammar packages. A missing grammar is reported as `parser_unavailable` for the affected file. Test cases requiring grammars are skipped when the extra is absent. Syntax errors produce a diagnostic and suppress symbol and call extraction for that file. No project build, language server, network lookup or execution of the analyzed code is required.

## Try it in memory

```python
from codecompass_slice.adapters import link, parse_file

analyses = {
    "lib.ts": parse_file("lib.ts", "typescript", "export function add(x:number){return x+1}"),
    "app.tsx": parse_file(
        "app.tsx",
        "typescript",
        'import {add as next} from "./lib"; export const View = () => <b>{next(4)}</b>',
    ),
}
records, stats = link(analyses)
assert stats["symbol_count"] == 2
assert stats["call_edge_count"] == 1
assert not stats["parse_errors"]
print([(r["source"], r["target"]) for r in records if r.get("type") == "calls_probable_target"])
```

The parser accepts a repository-relative POSIX path, a language name and UTF-8 source. Language names are `javascript`, `typescript`, `java`, `go`, `c` and `cpp`. A `.tsx` suffix selects the TSX grammar. The JavaScript grammar supports JSX. Use `cpp` explicitly when parsing C++ headers whose suffix would otherwise select C.

## Evidence model

- `parse_file` returns JSON-compatible data. Symbols carry an ID, a short name and a dotted qualified name, a bounded signature, owner ID and source ranges. UTF-8 byte ranges are zero-based and half-open. Line numbers are one-based and inclusive. Spans refer to declarations as parsed, so a variable declarator can start after the declaration keyword.
- Symbol IDs contain language, relative path, declaration start byte and qualified name. Reindexing changed files may change these IDs. Relink the complete analysis set after any edit.
- `link` accepts a mapping from relative paths to parsed files. File nodes come from the main snapshot pipeline. The adapters emit graph and semantic symbol nodes, file containment, nested ownership, local imports and probable call targets. Structural call edges deduplicate caller-target pairs. Semantic call records carry site positions and a resolution reason. Top-level calls use the file as source. Recursive self-edges are suppressed.
- `stats` separates parser failures, missing or ambiguous imports, unknown calls, and resolved graph counts. Dynamic expressions, shadowing and ambiguity leave calls unresolved. A call edge has heuristic confidence 0.75. This is a fixed annotation, not an observed precision estimate.

## Supported paths and limits

| Language | Examples of supported resolution | Limits |
|---|---|---|
| JavaScript and TypeScript | Relative files and directory indexes, named and default exports, namespace and named aliases, literal CommonJS require calls, const aliases, functions, arrows, class and object methods, this | No package registry, tsconfig paths, dynamic require, complete re-export chains or type-based method dispatch |
| Java | Classes, interfaces, records, methods, constructors, this, package-local classes, explicit and wildcard imports, static imports, method arity | No classpath, inheritance analysis or overload selection by argument type |
| Go | Package siblings, receiver method calls, import aliases, dot and blank imports, exported function names | Import folders are inferred from unique path suffixes. No module graph, build tags or interface dispatch |
| C and C++ | Quoted includes, functions, prototypes, an implementation that includes the declaration header, namespaces, using declarations, namespace aliases, classes and this | No preprocessor evaluation, compiler include paths, template instantiation or type-aware overload resolution |

The nearest named declaration owns a call. Function and class nesting are represented. Anonymous callbacks without a binding can be attributed to their enclosing declaration. Block-local shadowing is conservative and may suppress other calls in the same function. The parser cannot establish runtime behavior. Check the original source and use the project's compiler and tests to validate edits.
