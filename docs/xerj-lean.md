# Optional XERJ symbol retrieval experiment

Keep the channel off by default. [Observed ranks and release digests](xerj-lean-results.json) cover 24 real loopback queries to [XERJ rc.107](https://github.com/xerj-org/xerj/releases/tag/v1.0.0-rc.107). The service ran on CPU in a disposable, isolated filesystem with outbound connections denied, feedback off and API key authentication on. The Linux x86-64 musl archive matched the SHA-256 from the release metadata. The GNU build required GLIBC 2.43 on this host. Neither a release signature nor the full dependency chain was audited.

| Question variant | Search channel | Hit at 1 | Hit at 5 | Hit at 50 | MRR at 50 |
| --- | --- | ---: | ---: | ---: | ---: |
| Named | CodeCompass | 12/12 | 12/12 | 12/12 | 1.0000 |
| Named | XERJ | 12/12 | 12/12 | 12/12 | 1.0000 |
| Named | Additive | 12/12 | 12/12 | 12/12 | 1.0000 |
| Name removed | CodeCompass | 1/12 | 1/12 | 1/12 | 0.0833 |
| Name removed | XERJ | 0/12 | 1/12 | 1/12 | 0.0417 |
| Name removed | Additive | 1/12 | 1/12 | 1/12 | 0.0833 |

## Meaning of the result

The target is the first declaration ID recorded for each of the twelve [development questions](lean-dory-results.md). Each masked query deletes the exact target symbol from the original question. No answer text or relevance label was sent to XERJ. Both engines found the same single masked target in the top five. Removing a name can leave a question underspecified. These probes are neither human paraphrases nor a blind evaluation.

The local baseline flattens the file-ordered output of CodeCompass `Retrieval.lookup`. That implementation uses symbol aliases, term matches and path signals. XERJ uses a match query over tokens derived from the same 10,246 declaration names. It has no proof bodies, embeddings or path fields here. The additive policy appends novel IDs up to the remaining budget without reranking any local hit. Consequently a full local list leaves no room for improvement. No second rank fusion is performed. Combined times include local lookup, identity and count checks, transport and search, with a single sample per variant. They are unsuitable for comparing engine speeds. The experiment says nothing about answer correctness, agent performance, vector search or corpus packs.

## Reproduce the comparison

Use an approved local snapshot of the [same public Lean index](lean-chain-results.md). The CLI checks its expected manifest and the digest of the symbol catalog. Run from the repository root in an isolated offline environment. The export only writes a new NDJSON file.

```sh
umask 077
python scripts/xerj_lean_trial.py "$INDEX" export public-symbols.ndjson
```

For a disposable test node use the pinned musl binary with a private empty state directory outside indexed roots. In an isolated environment with outgoing traffic disabled the launch arguments are:

```sh
xerj --data-dir "$STATE" --bind 127.0.0.1 --port 19281 --disable-feedback --embed-mode lexical
```

Use a separate, trusted provisioning context. Send the export once via authenticated `POST /_bulk` as application/x-ndjson in batches of 1,000 documents (two lines per document, end with a newline). Require no errors. Refresh the printed index and verify exactly 10,246 documents. Use `POST /_security/api_key` to issue the following single-index role, replacing the placeholder with the exact printed name. Inspect the role and independently test its effective restrictions before use. Never give provisioning credentials to the reader.

```json
{"name":"cc-xerj-fixture","role_descriptors":{"cc_symbol_reader":{"indices":[{"names":["<printed index>"],"privileges":["read"]}]}}}
```

Provide the encoded scoped key as `CC_XERJ_READER_KEY` through the host's secret mechanism. The CLI has no indexing or provisioning API client.

```sh
python scripts/xerj_lean_trial.py "$INDEX" trial --port 19281 > trial.json
python -m unittest tests.test_xerj
```

The trial exits with code 2 if a provider measurement is incomplete. Unknown provider metrics remain null. To roll back, stop the test service, revoke its test key, remove disposable state and retain the normal CodeCompass entry points, which do not import the optional client.

## Trust boundaries and outstanding gates

- `codecompass_slice.xerj.Provider` accepts host-owned configuration and no endpoint URL. Mode `off` does no I/O. Mode `shadow` returns separate evaluation ranks and leaves selected local IDs unchanged. Only pass `selected` to downstream code. Mode `pilot` enables the bounded append policy. This is a separate experiment with no production agent or MCP wiring.
- The host must authorize the snapshot and questions before use, check freshness against the workspace, and deny private or unclassified input. This implementation supports the public benchmark only. No secret classification service or shared tenancy is assumed. The scope carries repository, revision and manifest. Each returned hit must match a locally known ID, derived symbol terms and a binding over the local file digest, declaration, line, path and scope. No remote text becomes agent context. Document count detects some stale indexes but cannot attest to the entire remote corpus.
- Only a literal loopback address is used. There are no redirects, proxy settings, external rerankers or automatic retries. Provider errors preserve the same local result, with a five-second cooldown and at most two concurrent lookups per instance. A caller scope mismatch is denied before lookup. Socket timeouts apply per operation. There is no global cancellation or service-wide queue.
- On the disposable service a scoped key could search its index. An attempted fixture write and search of a second fixture index both returned HTTP 403. The privilege summary nevertheless reported write and manage access. Do not rely on that summary or the role name alone. Independently validate the descriptor and enforcement in the isolated provisioning process. See the [pinned upstream security model](https://github.com/xerj-org/xerj/blob/aaaebb6d45e61eed8086aac099945d7e6f276c65/docs/SECURITY_MODEL.md). No production security approval follows from the probes.
- [Reader-1](https://www.xerj.org/blog/xerj-reader-1-waitlist) is advertised as a document extraction preview with a waitlist. No verified access, pinned runtime or Lean contract was available for that product. Reader-1 and JEV were not compared. No public contribution, external submission or provider activation occurred.
