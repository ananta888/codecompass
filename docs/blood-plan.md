# Blood integration plan

- [x] Recover and validate the sparse checkout. Establish the Python/Lean baseline.
- [x] Check upstream syntax, integer traps, runtime contracts and grammar licensing.
- [x] Exercise the pinned grammar, graph records, cache and relinking.
- [x] Lower a closed pure subset to Python with source maps and separate receipts.
- [x] Add an opt-in compiler adapter and VM comparison. Check refusal on digest or sandbox failure.
- [x] Run regression, negative, property and installed CLI checks. Record gaps.

## Validation still requiring external tools

- [ ] Run the official VM comparison with a trusted compiler and Linux namespaces.
  No Blood binary was installed and the host denied Bubblewrap network isolation.
  Compare successful values first. Trap equivalence is outside the current VM test.
- [ ] Run the optional CrossHair integration test in an environment with crosshair-tool.
  The local CLI refused the missing tool. No symbolic result was produced.

The local Python 3.12 run exercised the native grammar and Hypothesis 6.131.9.
Cold, warm and forced-full indexes of the sample were byte-identical.
The installed CLI produced 25 boundary cases and 122 cases with Hypothesis.
These counts describe this fixture and toolchain only.

Later backends: Go and Rust. Each needs its own checked arithmetic, contract and differential tests.
