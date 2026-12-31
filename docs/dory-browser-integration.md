# CodeCompass Dory browser integration plan

Design only, based on main `33f0a69f10f1b3bbcea9f5f5fc5647d1c7124f16`.
The [native receipt and isolated CPU port](../viewer/dory-native/README.md)
establish a native rectangular GDN baseline and a host-side bridge replay.
ROOT subsequently verified the browser WASM CPU operator on Chromium and Firefox.
ROOT86526 also passed [tiny CPU inference and two-tab ownership](dory-browser-cpu-receipt.md).
Real DMix inference, GPU placement and viewer timing remain **pending**.
Keep the [provider](../viewer/app/dory-browser.ts) unavailable in production.
The operator-only worker cannot load a GGUF.

## First release boundary

Proposed first target after the isolated tests is the top-level
`https://www.ananta.de/codecompass/lean-3d.html` viewer, including its map
and analysis views. Confirm the final URL, headers, isolation and actual
worker features on the candidate before enabling anything. Do not change
site-wide headers for the experiment. Keep `https://webrtc.ananta.de/codecompass/`
on its existing routes until a separate integration review. In particular,
test its hosted startup, SSO, Meet and [gateway policy](../deploy/meet_gateway/web.py)
independently. No redirect to a different host to obtain Dory.

The guarantee covers cooperating top-level tabs in one browser profile,
origin and storage partition. All viewer paths on that origin must use the
same lock names. The two hosts, separate profiles, private sessions and
devices have independent storage and ownership. Never promise device-wide
exclusion. Enabling both hosts later could permit two downloads and two
instances. Do not bridge them with frames, credentials or a service.
Reject embedded, opaque/file and unsupported contexts for this first route.
Regress the existing offline viewer separately.

## Ownership and takeover

Use one tab-owned dedicated inference worker. No follower can submit work to
it. This keeps prompts, replies, role states and cancellation private to the
owning tab. One resident allocation serves all three roles. Followers remain
usable for reading and rotating the graph.

| State in this tab | Visible German status or action | Allowed work |
| --- | --- | --- |
| Unloaded | Dory lokal · nicht geladen · Hier starten | Explicit start only |
| Contended | Dory läuft bereits in einem anderen Tab. Dort „Entladen“ wählen, dann hier übernehmen. | Retry availability or request release. No loading, download or queued question |
| Owner | Dory in diesem Tab · Prüfen / Laden / Bereit / Antwort läuft | One operation at a time. Show bytes, backend and Stopp |
| Release requested | Anderer Tab möchte Dory übernehmen. Entladen / Behalten | Only the owner may approve cancellation and unload |
| Closing | Dory wird entladen … | Disable starts and sends until cleanup finishes |
| Available again | Dory ist frei · Hier übernehmen | Explicit claim, reverify cache, create fresh state |
| Unsupported or failed | Dory lokal nicht verfügbar · reason | Retry locally or explicitly choose Browser-Qwen |

1. Create a per-attempt ID, abort controller and deadline **before** the first
   await. Deduplicate starts within the tab. Request the exclusive Web Lock
   `codecompass:dory:owner` with `ifAvailable: true`. Keep its callback pending
   from the first cache operation until teardown. Use a separate readiness
   result for the UI so it never waits on the lifetime promise to show Ready.
   A null grant means busy. A missing or denied lock API means unavailable.
   Never use lock stealing, a heartbeat timeout, localStorage or a channel
   message as authority. Keep these names stable across builds, model
   digests, roles, loop counts and CPU/GPU choices.
2. Only the winner may create the dedicated worker. Before opening model
   handles, initializing a backend or allocating weights, the worker takes
   a second exclusive, nonwaiting lock `codecompass:dory:resident`. Keep the
   lock callback pending for the full lifetime of the worker, including idle
   time between turns. This protects the gap if a page disappears while
   its worker is still shutting down. Acquire in owner → resident order only.
   If a previous worker still holds it, dispose the empty worker and report
   closing. Never initialize two runtimes. Verify lock support in both realms.
3. An optional BroadcastChannel carries only versioned, size-limited status
   hints and a request to show the release prompt. Use a fresh session nonce
   and monotonic sequence to ignore stale hints. No prompts, graph IDs,
   filenames, user IDs, model bytes, tokens, keys or commands to execute.
   Rate-limit requests. With the channel missing or messages lost, show
   manual unload and retry instructions. A release hint only enables a
   retry. Require a click and a new successful lock grant. Two contenders
   racing after release still produce just one winner.
4. **Stopp** immediately invalidates the turn ID, clears pending display
   updates and interrupts download, verification, load or generation. During
   generation erase that slot's KV, GDP, convolution, sampler, adapter and
   draft state and require an acknowledgement. Only a confirmed clean idle
   model can remain Ready. Stopping a load, a reset failure or an unresponsive
   worker triggers full teardown. A stopped turn cannot resume or be replayed.
5. **Entladen**, accepted takeover, route exit, pagehide and destruction all
   use the same idempotent shutdown. Invalidate the session, reject outstanding
   requests, abort streams, close files, discard partial writes, clear all
   roles, free runtime/device resources, then terminate the worker and revoke
   blob URLs. Allow up to two seconds for cooperative cleanup before forced
   termination. While holding owner, reacquire and immediately release the
   resident lock to check that the worker has gone. Release both locks and
   wait for the owner request to settle before announcing availability.
   A timeout or frozen tab never authorizes an overlapping load. With uncertain
   cleanup show closing and retry the guard, never report confirmed free memory.
   Worker termination alone has no memory reclamation receipt.
6. On crash, missing acknowledgement or back/forward-cache restore, invalidate
   old callbacks and handles. Require fresh grants and explicit restart. Never
   rely on pagehide, timers or channel delivery for correctness. If an owner
   is suspended, ask the user to reopen it and unload or close it. Do not evict
   a healthy owner merely because its tab becomes hidden.

### Shared verified storage

For the upcoming one-file trial use **Use file once**. Keep the existing
file as the only physical copy and skip OPFS import. The following design
applies to a later visitor cache with one persistent destination.

- Use the existing [exact identity check](../viewer/app/dory-browser.ts) for
  DMix Q4_K_M, 2,687,700,128 bytes, SHA-256
  `432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d`.
  Only one committed OPFS entry per digest. Keep storage independent of
  runtime, role and loop settings. No model in localStorage, service-worker
  cache, second wllama URL cache or cross-tab messages.
- Serialize cache inspection, import, publication and deletion under the
  same ownership protocol. Confirm no prior resident before mutation.
  Rehash the exact file snapshot before loading it. Check quota and
  available memory separately. Give explicit local file selection or,
  only after ROOT approves distribution and capacity, an opt-in fixed
  same-origin download with license, size, progress and abort. No arbitrary
  URL, redirects, cookies, referrer, proxy or background fetch.
- Stream bounded chunks in the worker into a temporary entry while hashing.
  Reject excess bytes immediately, premature EOF, HTML responses and digest
  mismatch. Close before publishing a small committed record pointing to
  the verified file. Treat incomplete records and orphan files as invalid
  after a crash. Never assemble a second full buffer. On storage failure,
  offer a verified file-only session with the same locks and no persistence.
- Unload leaves the verified file. Delete requires explicit confirmation,
  teardown and both guards before removing the commit record and bytes.
  A follower cannot delete under a running model. Cache reuse in another
  tab still requires takeover. A missing or corrupt entry requires renewed
  acquisition consent.

## Route and streaming integration

- Add a distinct `browser-dory` route in [Chat](../viewer/app/chat.ts).
  Keep `browser` for Qwen and `cfg.model === 'dory'` for the existing
  loopback server. Handle the new route before provider dispatch and
  `ensureQwen()`. Update settings, route summary, readiness, role changes,
  reset, destruction and restoration together. Restore local intent before
  hosted `ngOnInit` can choose `free`. Invalidate pending provider callbacks.
  Preserve current defaults for users who never opt in.
- Never route failures through `cloud()`, `fallbackRoute`, community,
  budget, own-key, loopback, Meet, remote tools or speech. Disable outbound
  sharing of Dory content, including previous answers and drafts. Switching
  to Qwen requires an explicit action, completed unload and a fresh question.
  No prompt survives a takeover or provider switch.
- Snapshot selected node, evidence, role, loop count and turn ID at send.
  Only the owner can submit. Map viewer indices 0/1/3 to Ananta/Infinity/Luna
  slots 0/1/2. Reject unsupported roles. Serialize turns. Role changes must
  select isolated slots without calling the Qwen engine release path.
  Cancel and invalidate an in-flight turn when its node changes. Camera
  rotation alone must leave the turn intact.
- Keep tokenization, hashing and inference off the UI thread. Bound outstanding
  chunks with acknowledgements, batch text updates at most once per animation
  frame and flush the last chunk on normal completion. Drop late messages
  by session and turn ID, including pending animation callbacks. Keep the
  graph mounted, preserve camera position and never steal keyboard focus.

## Acceptance and maintained TODO

ROOT schedules builds, graphics and weights separately. Checked items have evidence linked below.

### 1. Browser operator gate

- [x] Build the frozen CPU port in its reserved slot. In a separate browser
  slot run its [actual test page](../viewer/dory-native/wasm/index.html),
  abort mid-run and restart. Require all 16 ordered completions, every
  layout, packed update, state and third-update view against both references.
  ROOT11848 built the pinned image target. ROOT46324 passed the real entry
  in both browsers. See the [operator receipt](../viewer/dory-native/README.md).
  The [full graph experiment](../viewer/dory-native/full/README.md) is separate.
- [ ] In a separate instrumented GPU-requested build, require rectangular
  64-key/32-value GDN rejection on WebGPU and synchronized CPU completion
  for both passes and phases. Preserve the [pinned backend restriction](dory-browser.md).
  A missing device is untested. A rectangular GPU dispatch fails this pin.

### 2. Ownership and synthetic 3D stream, no weights

- [x] ROOT86526 validated both Web Locks, follower rejection, Stop during
  tiny loading, explicit takeover and absence of stale output in Chromium
  and Firefox on the [isolated lab page](../viewer/dory-native/full/index.html).
- [ ] Extend deterministic source tests for simultaneous claims, stale
  status hints, lost channel, double-click, rejected release and suspended
  owner. Then use two and three real pages in one browser context. Race cold
  starts and warm takeovers, abort each phase, reload, navigate back, close or
  crash the owner and try deleting from a follower. Include lock denial, stale
  partials, wrong digest, quota exhaustion and a second path on the same origin.
  Force a late chunk after takeover. Verify no cross-tab content or stale UI.
  Instrument successful lock grants, live inference workers, weight allocations,
  cache publications and transfers with anonymous counters. Require at most one
  resident instance, one cold transfer, zero warm transfers and zero unauthorized
  sends. Exercise the other host as an independent, disabled route.
- [ ] Add a test-build-only synthetic worker behind the same provider and
  stream callbacks. Keep it inaccessible to public flags and URLs. Emit 240
  numbered chunks at 40 ms intervals, then test a burst and a deliberately
  late chunk after cancellation. No model, remote service or private data.
  Record synthetic results separately from inference. Use the same graph,
  viewport, camera, label settings, hardware, browser build and refresh rate
  for each pair. Keep the measured tab foreground.
- [ ] Follow [the existing smoke path](../viewer/smoke.py) through **Vernetzung
  → Geführter Weg**, then click **Weiter ›** four times to select `primeError`.
  Assert node ID `lean:New/Endgame/PrimeError.lean:38::primeError`. Select **3D
  Graph** if needed, verify `app-graph-3d-view canvas` and the selected
  `.detail-title`. Open **Chat öffnen** and the experimental local route via
  **⚙ KI → Fertig**. Verify the selected explanation remains visible and the captured
  evidence matches that node. Drag on empty canvas space, verify changed
  camera orientation and unchanged selection. In `.gv-detail cc-chat`, choose
  **Rolle**, type a synthetic marker in **Frage**, click **Fragen**, rotate
  again during streaming and type a second unsent marker. Check visible input,
  ordered output, preserved focus and continuing camera movement. Click the
  exact chat **Stopp** after visible chunks, never the narration control.
  Verify **Gestoppt**, no further text, an enabled fresh turn and **Entladen**.
  Repeat with a node change, all three roles and a complete uninterrupted run.
- [ ] Cover the second entry in [main.ts](../viewer/app/main.ts) through
  **Analyse → Ananta · Beweisschritte / Infinity · Beispiel / Luna · Prüfung**.
  Check `prepareExplanation` prefills and focuses the right question without
  sending. Verify the selected topic, then **Fragen → Stopp**. Also test
  **Diesen Eintrag in 3D öffnen ↗** with the same topic.
- [ ] Compare three interleaved rounds after warm-up. Measure the unmodified
  base viewer with chat open and identical drag and typing, the candidate
  idle, then the candidate streaming. Use the same scripted input timestamps
  and duration, excluding navigation and graph settling. Keep base sends
  disabled and never submit the control question to another provider. Compare
  streaming against both idle traces. Record per-run
  frame count, median/p95/max animation-frame gaps, gaps over 50 ms, actual
  camera changes, key/pointer event-to-next-paint estimates, lost keystrokes,
  Stop-to-visible-idle and Stop-to-worker-ack separately. Use browser event
  timing when available and label next-frame proxies separately. Capture
  long tasks where supported. No frame-rate claim from animation ticks alone.
  Report raw values and paired deltas. Proposed regression flags are p95
  frame gap above 1.25× base, p95 input delay above base by 50 ms, or visible
  stop taking over 250 ms. These proposed thresholds have no measured results yet.
  Lost input, frozen rotation, wrong evidence or any late token fails the run.

### 3. Real inference and placement after separate clearance

- [x] Prepare the [versioned full-model source and synthetic GGUF](../viewer/dory-native/full/README.md) with host checks.
- [x] Compare native and WASM tiny logits and tokens at loops 2, 1, 3 and 4.
  See the [isolated CPU receipt](dory-browser-cpu-receipt.md#cpu-evidence).
- [ ] Complete the [wasm32 boundary probes](dory-browser-cpu-receipt.md#wasm32-before-real-weights).
  Check DMix tensor types, override termination, effective graph loops,
  explicit slot binding and erasure acknowledgements. Measure weights, scratch, upload staging,
  per-loop recurrence and KV against wasm32 and actual device limits. Fail
  closed on unsafe fit. Start with one immutable base, three 1,024-token
  slots, F16 KV, batch 128, one compute thread, zero RPC, no adapters, no
  context shift and at most 256 generated tokens within each slot.
- [ ] Only after ROOT clears the pinned model, compare serial native CPU,
  browser WASM CPU and GPU-requested runs. Use identical public synthetic
  ChatML token IDs, greedy decoding, seed 42, 32-token cap and last-loop
  attention KV. Start at two loops, repeat at 1, 3 and 4 with serial reloads.
  Compare A/B/C/A with clean per-role baselines, then repeat after Stop,
  takeover, device loss and cache recovery. Record finite logits, top token,
  EOS, token IDs, first divergence, cold/warm timing and peak memory.
- [ ] Capture actual scheduled and synchronized backend work by operation,
  loop and phase. CPU-only math stays **WASM CPU**. Report **mixed** only
  with CPU rectangular GDN and additional completed WebGPU math such as
  `MUL_MAT`, `SSM_CONV` or `FLASH_ATTN_EXT`. Adapter detection, transfers
  and requested layers are insufficient. Missing evidence stays unverified.
  Compare eligible pairs with `node viewer/compare-dory.mjs < pair.json`
  using the [capture contract and hardware matrix](dory-browser.md).
  Investigate differences before release. On device loss discard the turn
  and offer a verified local CPU restart without replay.
- [ ] Repeat the real viewer interaction and privacy tests on Chrome and
  Firefox across Radeon 780M, identified RTX, Android and Fairphone where
  available. Check offline generation, zero outbound content and unchanged
  R19, Qwen and explicit server behavior. Record unsupported configurations
  and reasons. ROOT retains release and deployment control.
