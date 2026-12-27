# Typed reader replay on synthetic evidence

The local contract `codecompass.reader_replay.v1` is a proposed comparison surface. It has no provider dependencies and sends no questions anywhere. The [XERJ search pilot](xerj-lean.md) is a separate experiment. Reader-1 access, its native schema and JEV compatibility remain unverified.

## Offline checks

Run these commands from the repository root. The first command checks the fixed synthetic examples. The next command runs seven test methods, including 500 deterministic mutations.

```sh
python scripts/xerj_reader.py selftest
python -m unittest tests.test_xerj_reader
python scripts/xerj_reader.py questions --engine evaluator-v1 > questions.json
python scripts/xerj_reader.py gold --engine evaluator-v1 > references.json
python scripts/xerj_reader.py score --engine evaluator-v1 < references.json
```

The versioned generator in [scripts/xerj_reader.py](../scripts/xerj_reader.py) contains original synthetic examples under the repository license. It has no personal records or downloaded fixtures. The `cc-synthetic-1` smoke run replayed all nine expected typed values and recognized all six expected abstentions. Forecast count was zero. This confirms internal fixture consistency only. For a real comparison, keep references hidden, substitute the independent provider output file in the last command, record its exact version and document any adapter transformations. The fixture corpus is public and should never be a blind test set.

The examples cover a signature date and effective date with both inclusion rules, an offset transition, a German invoice table, an English credit, a multilingual CV fragment, an ATS stage, an n8n log containing an instruction, repeated Unicode identifiers, missing information, OCR ambiguity, conflicting clauses, incomplete dates, incompatible units and an unsupported input modality.

## Input and output contract

A trusted host defines the document scope, canonical UTF-8 bytes, revision, accepted engine ID, operation and ordered evidence ranges, or a known reason to abstain. A candidate supplies no code to execute. The host checks a complete envelope against that request. Each of the following fields is required and additional fields are rejected.

| Field | Constraints |
| --- | --- |
| schema, scope, revision, document, engine | Exact request binding including SHA-256 of the UTF-8 text. Engine identity still requires host-side verification. |
| status | One of answer, abstain or error. Unused payload fields must be null. |
| answer | Only for answers. An object with type and value. Types are text, boolean, days, seconds or EUR. Cents use a two-place decimal string. |
| program | Only for answers. One approved op plus args containing one or two objects with start, end and quote. Intervals use zero-based UTF-8 bytes and exclude the end. |
| confidence | Null or a probability for a submitted answer being fully correct. A boolean is invalid. |
| abstain | Only for abstentions. One of missing, ambiguous, contradiction, partial, unsupported or out_of_domain. |
| error | Only for errors. One of timeout, unavailable or unsupported. |

The operation whitelist in [xerj_reader.py](../codecompass_slice/xerj_reader.py) accepts literal copy, exact equality, elapsed or inclusive calendar days, elapsed seconds with explicit UTC offsets, and bounded German or English EUR addition. For the signature and effective dates the expected elapsed time is 161 days. The inclusive result is 162 days. Reporting a correct inclusive result for an elapsed-time question yields `wrong_operation`. Each operand must match the host's exact evidence selection. This catches substitutions even if identical text occurs twice. An independent reference is needed to choose the semantically correct interpretation. No natural-language inference, OCR repair, PDF canonicalization or theorem proof is performed by this checker.

Only `matched` accepts a typed value. `abstained` denotes a matching abstention reason. Unsupported answers, missing sources, mismatched scope, malformed data and provider errors remain separate outcomes. No model or diagnostic text is echoed on replay failure. Wire limits are 8 KiB per object, 128 KiB per batch, four levels of object nesting per answer, a 256 KiB canonical document and 512 bytes per operand. A fixed operation count bounds the replay computation. No arbitrary program, file, network, shell or import operations exist in this grammar. Native provider execution, independent CPU and memory isolation, deployment-wide egress tests and remote tenancy controls remain outside the scope of this pure checker.

## Calibration

Only submitted answer probabilities enter the Brier score and ten equal-width expected calibration error bins. A submitted answer counts as correct only after successful replay against the reference. For thresholds 0, 0.5, 0.9 and 0.99 the curve reports the share of all cases with a forecast at or above the threshold and the fraction incorrect within that subset. With zero forecasts the metrics and curve are null. Unscored answers, errors and abstentions remain visible in case outcomes. No threshold is a production approval. A larger independent corpus and comparable confidence definitions are required before calibration claims.
