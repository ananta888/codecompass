# Pinned Lean GGUF overlays

Each ZIP includes 85 experimental rank-four key adapters, a fitted-state manifest, origins and notices. No model binaries, prompts, role memories or reference answers are bundled. These are additive updates to `blk.0.attn_k.weight` fitted by [neighbor-key regression](../scripts/lean_domain_lora.py). The five roles use different token gaps. This objective uses frozen lexical features. It does not train a causal language model, certify proofs or demonstrate improved answers.

| Archive | Source tokens | SHA-256 |
| --- | ---: | --- |
| [Qwen3 1.7B Q4_K_M](lean-qwen-overlays.zip) | 2,615,803 | `6cf5e717c98ca84eac17b9e9fc2482da35681ae26318dbba1093b952ec1da455` |
| [Dory2.0 4B DMix Q4_K_M](lean-dory-overlays.zip) | 2,829,560 | `1b052e1c37c9233263e716df20d2e75e16d811f2302ce893f8864e3496c69ec2` |

Both catalogs cover all 794 files in the compact Lean corpus at `lsernau/grh-lean` revision `72fead102f663d5c7a407964a13dc0cf9d977207`. The catalog digest is `130d7f87d3abf3e8c6cd0bb128384255fa5196815c62b623ed4cb9449f4da3cd`. The manifest hashes sorted path and content-hash pairs, which differs from the inventory encoding of the [causal trainer](lean-causal-lora.md).

## Check and serve

From the repository root, use local, trusted models and the [matching llama.cpp builds](lean-dory.md). These checks and the loader require Python 3.11 or later with only the standard library. The runner must have access to its matching shared libraries.

```sh
python scripts/lean_overlays.py qwen verify --base "$Q_MODEL"
python scripts/lean_overlays.py dory verify --base "$D_MODEL"
python -m unittest tests.test_lean_overlays
```

Omit `--base` only for an archive integrity check. Both original model files passed the SHA-256 checks. All 170 adapters passed exact GGUF layout, shape, length, finite-value and nonempty-tensor checks. The integration smoke test exercised five role slots per base with the final-domain second checkpoint. These checks do not measure mathematical accuracy.

For example, start one dedicated server in the foreground:

```sh
python scripts/lean_overlays.py qwen serve --base "$Q_MODEL" --binary "$Q_BIN" \
  --domain final --step 2 --port 19311
```

In a second terminal configure the [role harness](lean-roles.md) with the same model and port:

```sh
umask 077
python scripts/lean_overlays.py qwen routes --port 19311 > "$ROUTES"
export CODECOMPASS_ROLE_ROUTES="$ROUTES"
python -m codecompass_slice mini --roles --repo "$SRC" --index "$INDEX" \
  --server http://127.0.0.1:19311 --question 'Explain riemannZeta_eq_zero_re.'
```

Set ROUTES to a new private filename outside the source tree. For Dory replace qwen with dory in both commands and use D_MODEL and D_BIN in the server command. The Dory profile requests two internal loops and last-loop attention KV storage. Choose separate ports for simultaneous processes. Stop the foreground server to discard the private staging directory. Unset CODECOMPASS_ROLE_ROUTES and restart an unmodified server to return to the baseline.

- The eight groups are analytic, arithmetic, algebra, geometry, representations, local, construction and final. Step 1 uses the first deterministic half of a domain. Step 2 recomputes the fit from both halves of that same domain. It already includes step 1. Loading the two together would double-count the first batch. No other domain is inherited.
- The default `--domain all --step 1` is a separate fit across all eight domains. There is no all-step-2 checkpoint.
- Each invocation loads only five adapters with global scale zero. The client requests one active role ID at scale one. IDs 0 through 4 correspond to planner, creator, critic, verifier and finalizer. A plain server request without these routes does not apply the role-specific overlays.
- The ZIP digest is verified before reading members. Only known flat names are accepted, with fixed entry limits. The loader writes five predetermined filenames to a temporary directory, never extracting arbitrary ZIP paths. It checks the exact base digest before launch. The host supplies the trusted binary and must keep the model file immutable during startup. Digest pins assume a trusted copy of this code.

## Rebuild the distributable

Only the pinned generated outputs are accepted. Use the complete directory containing the original 85 GGUF files and manifest.json. Supply the unchanged compact edition LICENSE, NOTICE and ATTRIBUTION.md in COMPACT. Supply the OpenMDW-1.1 text for Dory. The original source documents and model notices in the bundles describe their respective origins. The deterministic ZIP uses stored entries, sorted names, fixed timestamps and fixed permissions.

```sh
python scripts/lean_overlays.py qwen pack --input "$Q_FITS" --licenses "$COMPACT" --archive "$OUT/qwen.zip"
python scripts/lean_overlays.py dory pack --input "$D_FITS" --licenses "$COMPACT" \
  --openmdw "$OPENMDW" --archive "$OUT/dory.zip"
```

The packer never overwrites an archive. A new dataset, changed coefficients or a different binary layout requires reviewing and updating the pins. The tests rebuild both archives from the bundled bytes and compare digests. Numerical reproducibility of the original solver on different hardware is a separate question.
