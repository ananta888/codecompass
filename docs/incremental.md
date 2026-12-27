# Incremental analysis cache

```python
from codecompass_slice.indexer import RepositoryIndexer

worker = RepositoryIndexer(repo_root="src", index_path="build/graph.json")
first = worker.index()
again = worker.index()
print(again.summary["incremental"])
full = worker.index(incremental=False)
assert again.manifest_hash == full.manifest_hash
```

The cache for this example is <code>build/graph.analysis-cache.json</code>. Index, manifest and cache paths are excluded from the input snapshot. Each admitted Python, Lean or adapter file is keyed by its repository path, source SHA-256, language and parser version. The version includes the interpreter cache tag and the polyglot adapter version. Bump the prefix of PARSER_VERSION in incremental.py when changing a file parser or its data format.

Every run scans the tree and checks the bytes read against the snapshot, including on cache hits. On a hit the indexer reuses unlinked analysis. It always rebuilds module visibility, import resolution and graph edges against the complete current set of modules. This keeps unchanged callers correct when their targets change or a new candidate makes a formerly unique reference ambiguous. A rename removes the old identity and parses the new one. The final graph and manifest are written anew. This is a parsing optimization, so graph construction or disk I/O can still dominate elapsed time.

## Diagnostics

- parsed counts new or reprocessed source files. reused counts files served from cache.
- removed counts old entries absent from the current set of supported files. A forced full run skips reading the old cache and cannot count removals.
- invalid counts corrupted payloads or entries. A damaged entry alone causes a single reparse. Unknown schema or parser versions require a full refresh.
- cache_status normally reports cold, warm or full. Other states are invalid, version_changed, oversized, unsafe_path and write_failed.
- A full run skips cache reads and regenerates the cache after a successful index. A failed graph write leaves the old cache intact.

The cache uses JSON, deterministic per-entry checksums and atomic replacement of a temporary file in the same directory. The size limit is 64 MiB. Checksums detect accidental corruption. They do not authenticate an untrusted cache. Store these local artifacts in a trusted, private directory because signatures and symbol text may contain source excerpts. Force a full run before relying on an index copied from another system.

Run the regression tests with `python -m unittest tests.test_incremental`. They compare graph and manifest bytes after additions, edits, renames, deletions and cache damage. They also verify that a warm run skips the parsers, still validates the source and still resolves links.
