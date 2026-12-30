# Water split verification candidate

This additive candidate builds on the frozen Blood adapter listed in
[blood-water-sources.json](blood-water-sources.json). It changes only examples,
test tooling, tests and documentation. Run it from the CodeCompass checkout with
the original installed CLI and pinned grammar. It has no provider dependencies.

## Plan and status

1. Done. Verify the official Linux compiler release signature, archive digest,
   MIT license, compiler and standard store. Pin the toolchain separately from the adapter.
2. Done. Lower two reviewed scalar functions, retaining their individual CLI receipts,
   source maps and graphs. Reject unsupported syntax before execution.
3. Done. Run the same 256 pairs on native Blood and the emitted Python. Compare both
   to an independent oracle. Check a deliberate mutation and publish a separate graph.
4. Open. A general compiler-correctness proof and equivalence outside this fixture
   are beyond the finite experiment. This release's help lists no standalone
   `verify` command. No solver proof is claimed.

## Toolchain provenance

[Blood v0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28) has a signed
GitHub release attestation. The release tag points to
[`c3b7430d145ebedb7248e0b92a86780d14c8c211`](https://github.com/anomalyco/blood/tree/c3b7430d145ebedb7248e0b92a86780d14c8c211).
The archive digest also appears in the [subsequent bootstrap seed pin](https://github.com/anomalyco/blood/blob/d4d73b35ab1aa25b6e0ddda351e95766b462f0ae/.github/release/seed.json).
The extracted [license](https://github.com/anomalyco/blood/blob/c3b7430d145ebedb7248e0b92a86780d14c8c211/LICENSE)
matched the source byte for byte. The release signature authenticates the
published archive. It does not certify the source-to-binary build process.

The local verification used GitHub CLI 2.108.0's TUF-updated GitHub trust root and
Sigstore Go v1.4.2 with the GitHub Releases SAN, signed timestamp and artifact
digest. The signed statement's repository, tag and commit were checked separately.
For an authenticated modern GitHub CLI, the following shorter release verification
command implements the GitHub release policy.

## Minimal replay on Ubuntu 24.04 x86-64

Use an x86-64-v3 CPU, user namespaces, Bubblewrap, util-linux, binutils, GCC 13,
libc6-dev, libllvm18 and libclang-cpp18. Here the last two were already installed
at 1:18.1.3-1ubuntu1. Only the matching Clang driver and headers were extracted
locally. No privileged installation, shell installer, compiler rebuild or model
download is needed. Use a fresh private directory and LF fixture bytes.

```bash
set -euo pipefail
tools=$(mktemp -d)
out=$(mktemp -d)/water
archive=blood-0.0.28-linux-x86_64.tar.gz
release=https://github.com/anomalyco/blood/releases/download/v0.0.28
curl -fsSL "$release/$archive" -o "$tools/$archive"
gh release verify-asset v0.0.28 "$tools/$archive" -R anomalyco/blood
(
  cd "$tools"
  printf '%s  %s\n' 6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b "$archive" | sha256sum -c -
  tar xzf "$archive" blood std-store LICENSE
  base=https://archive.ubuntu.com/ubuntu/pool/universe/l/llvm-toolchain-18
  for pkg in clang-18 libclang-common-18-dev; do
    curl -fsSL "$base/${pkg}_18.1.3-1ubuntu1_amd64.deb" -o "$pkg.deb"
  done
  printf '%s  clang-18.deb\n' 628b16701014ef7ad648380b20ea74b90dd543857f933b3e34d2fc042783de25 | sha256sum -c -
  printf '%s  libclang-common-18-dev.deb\n' d41631bb752815a8196261d1030c096591c59678c8adfbf2e6a740a691b49e80 | sha256sum -c -
  dpkg-deb -x clang-18.deb clang
  dpkg-deb -x libclang-common-18-dev.deb clang
)
.venv/bin/python -m scripts.verify_blood_water --tools "$tools" --out "$out"
.venv/bin/codecompass node --repo "$out/sources" --index "$out/graph.json" --node-id receipt:water
BLOOD_WATER_TOOLS="$tools" BLOOD_COMPILER="$tools/blood" \
  BLOOD_SHA256=988ce52183d0709b86602a9cc49d8a83282b25a636c196c384806868568cba10 \
  .venv/bin/python -m unittest tests.test_blood_index tests.test_blood_python tests.test_blood_water
```

The [upstream Linux build](https://github.com/anomalyco/blood/blob/c3b7430d145ebedb7248e0b92a86780d14c8c211/tools/build-linux-compiler-release.sh)
is self-hosted. Its [seed](https://github.com/anomalyco/blood/blob/c3b7430d145ebedb7248e0b92a86780d14c8c211/.github/release/seed.json)
is 0.0.27. The [minimal source closure](https://github.com/anomalyco/blood/blob/c3b7430d145ebedb7248e0b92a86780d14c8c211/tools/bootstrap-members.txt)
consists of std, compiler, pkg/binfmt, pkg/core, pkg/diff and pkg/verify.
The release process builds blood.drive.main with the seed and then the sealed
standard store with the new compiler. Linux packaging adds a glibc sysroot and
release-specific flags. This experiment used the signed binary and built only
the native fixture. A byte-reproducible compiler rebuild was not attempted.

## What the receipt establishes

- The manifest binds both reviewed definitions, package, compiler and Clang.
  Tree hashes cover sorted regular-file SHA-256 lines with paths relative to
  the tool directory. The test runner refuses a different toolchain.
- The compiler sees an isolated copy of the exact fixture and generated harness.
  Bubblewrap separates the network and filesystem. The source and standard
  store are read-only, with a fresh private compiler database. The harness
  uses the existing sandbox with a 64 MiB per-file limit for native linking.
  Check, map, show and native test outputs are saved separately. A failure
  leaves no final receipt.
- Native Blood emits 512 scalar observations through 16 uncached row tests.
  The harness contains no predicted values. Engine, row identity, completion
  and source-line positions are checked before comparison. The two individual
  CLI bundles use the VM on returning boundary cases separately.
- Python runs in isolated mode on bytes matched to the reviewed lowering.
  Rows in `cases.json` use [surface, underground]. The oracle computes
  underground as min(input, capacity) and surface by subtraction. Every
  ordered pair of i64 values in 0 through 15 is covered, including equality.
- Of 256 pairs, 136 were uncut and 120 clipped. Totals were 680 surface and
  1240 underground. The translated mutation adds one on the clipped branch.
  It was detected 120 times, including 15 postcondition violations at zero
  capacity and 105 additional oracle mismatches. Bounds alone are insufficient.
- The combined graph links both source functions and both Python functions to
  `receipt:water`. The top-level receipt hashes the graph and evidence files.
  Compare case tables for reproducibility. Compiler telemetry varies across runs.
  A complete finite match applies only to these artifacts and this domain.
