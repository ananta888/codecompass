# CodeCompass on the existing Meet host

The CodeCompass deployment is a separate Angular viewer, web service and API
gateway on the existing Caddy/HTTPS and Keycloak realm `ananta`.
No GPU, local inference server, Docker-in-Docker or Meet restart is required.

## Public paths and identity

- SPA /codecompass/ and API /codecompass/api/; dedicated Caddy matchers preserve
  the existing WebRTC catch-all and rendezvous routes.
- Keycloak codecompass-browser confidential BFF client, S256 PKCE, exact callback
  /codecompass/api/auth/callback, codecompass-api audience, five client roles.
  Session is opaque Secure/HttpOnly/SameSite=Lax, access token only in server
  memory; users may reauthenticate through SSO when short access tokens expire.
- Authenticated visitors without an explicit CodeCompass client role are guests; never infer user/admin from sign-in. A server-owned guest-trial.enabled flag explicitly permits budgeted chat/completions, JEV decisions, and the strictly free Fish model for authenticated guests, not admin. Anonymous requests remain denied. Assign explicit user/teacher/premium/admin through Keycloak after verifying account and authorization.
- Admin UI /codecompass/api/admin; API config/usage require admin, with JSON
  validation, global/day/month/user/group ceilings and more restrictive per-ID
  overrides. Config version files and SQL tables are backwards-compatible.

## Providers and budget

- Browser Qwen and LoRA unchanged; hosted mode hides local Dory-server mode.
- DeepSeek and OpenRouter direct BYOK keep their key in tab memory; no artificial
  wait. Community chat uses authenticated /chat/completions, a small allowlist
  and server-only secrets. DeepSeek Flash and OpenRouter V4.1 Flash are enabled
  only under verified cost ceilings, no arbitrary model routing or tool calls.
- TypeSafe JEV 1.16 is a structured yes/no decision with confidence, not a chat
  model. /decision accepts a bounded text question and an optional PNG/JPEG
  (280–768px, size limited), opt-in image header, no URL or arbitrary assets.
  The viewer resizes/pads small images; own key mode goes directly to TypeSafe.
- Fish /audio/speech accepts only three fixed German reference voices and exact
  fish-audio/s3-pro:free; no paid alternative, no redirects. Existing browser
  voice fallback, cooldown, stop and Trio readout preserved.
- Owner ceilings in this deployment are USD 1/day and USD 10/month, default
  USD 0.1/user/day and USD 0.3/group/day. SQLite atomic reservations enforce
  aggregate/user/group input bytes, requests, parallelism and cost ceilings.
  Reserve worst-case charge before paid calls; retain conservative reservation
  even on failures and record provider-reported or conservatively estimated
  amount separately. Paid overrun locks the paid paths. Prices were reviewed
  against official DeepSeek, OpenRouter and TypeSafe sources on Dec 27;
  paid paths fail closed after Jan 3 until a new explicit pricing review.
  Upstream OpenRouter max_price restricts paid token prices; its workspace
  balance/credit cap is separate from application limits. A configurable
  factor (default 5) paces community responses, up to the browser time budget.
- /profile?dataset persists per authenticated subject. Viewer explicit save/load
  transfers only levels, skills and quiz scores for a hashed dataset ID, not
  whole browser storage, API keys, chat history or private projects. www and
  webrtc remain separate browser origins; import the desired profile explicitly.

## Build and rollback

Use the known public Lean map/LoRA from the existing published artifact (extract
only the public payload/adapter), or documented Lean build path. Build from
checked-out revision with `npm ci`, `node check.mjs`, `npm run build -- MAP ADAPTER LABEL`.
Angular partial libraries are linked at build time (AOT); no unsafe-eval is
allowed. Add `<base href="/codecompass/"><meta name="cc-speech" content="session"><meta name="cc-hosted" content="true">` inside head for hosting. Docker
web.py computes script hashes, serves precompressed HTML if present, blocks
local/arbitrary endpoints. Keep only the final HTML (and gzip), gateway.py,
web.py, admin.html and Dockerfile in isolated build context; never include secrets.

Build off-host in WSL using the existing node runtime; tested static revisions
can add a small image layer from the already installed base, no new model
downloads. Pin the verified image; separate project `docker compose -p codecompass`
with existing network, root-owned secrets directory read-only to UID10001,
private SELinux `:Z` mount labels. No host ports. Use `provision_keycloak.py`
only with authorized server-side access; it refuses drift and never logs keys.
Preserve existing Meet containers; use routing operator from Meet deployment
branch for one-time Caddy activation. Before app upgrade create SQLite backup
and verify integrity; rollback to prior image tags and preserve app data.
No secret contents in Git, build files, logs or chat.

## Release evidence and limitations

- 8 Caddy route/rollback tests, 15 gateway tests, real Caddy 2.11 validation,
  both candidate services healthy and Meet baseline unchanged.
- Fish live upstream: all three voices returned different valid MP3 headers;
  real authenticated public browser decoded Ananta and Infinity, Luna returned
  an upstream error on one attempt. Intercepted mobile Chromium smoke validates
  all three MP3 decodes, Trio order, abort, fallback, 429 cooldown and key clearing.
- Real paid acceptance (tiny prompts, reserved): DeepSeek and OpenRouter
  returned 5; JEV texto correct; blind red/blue 320px images returned .99/.01
  probability on the same red question. Those are narrow functional tests,
  not a broad model-quality score.
- Mobile emulation: 390px viewport, no horizontal overflow, provider options,
  explicit profile/voice actions, curated DepthBounds learning example L1–L5,
  quiz and source navigation. Real Fairphone rendering and other browsers
  remain separate device acceptance.
- Existing corpus has terse one-sentence explanations for thousands of
  lemmas, including DepthBounds 5689; the selected lemma has a curated,
  source-grounded study path, not a newly verified Lean proof or trained
  model. General agent prompts and interactive references apply more widely.
  Rich multi-level explanations for the entire corpus and Meet room sharing/
  presenter-follow are tracked separately in issue #1; no false claim of completion.

Coordination: https://github.com/ananta888/codecompass/issues/1

## R7/R8 release acceptance (27 Dec 2026)

- Review against the user-owned [Keycloak Human Guide](https://github.com/ananta888/keycloak-oidc-human-guide): fixed issuer, audience, intended client, live introspection, verified subject, CSRF origin, role checks and atomic quota reservations. The previous implicit user fallback was retired; legacy authenticated_default_user=false is persisted and the code never grants a spending role implicitly. Sixteen realm users had zero dedicated explicit role assignments; owner admin identity remains to be verified. Guest inference is an explicit, revocable trial with at most twenty requests and USD 0.10/day under existing global/group limits. Chat, JEV and strictly free Fish share the same per-participant ledger and quota. No manual role assignment is needed for new authenticated participants; admin and delegated roles remain separate. BYOK and browser speech remain alternatives. No anonymous inference. Full delegated-administration, revocation and data lifecycle review remains separate; no claim of total compliance.
- OpenRouter free router and specific zero-price allowlisted model variants use max_price=0, no paid fallback, and reject unverified free cost. Live router returned 5 with zero cost. Individual free variants and a later actual guest free request returned upstream rate limits. Real roleless Keycloak guest completed a budget Trio with three responses, admin denied, zero browser JS errors. Synthetic user removed.
- R8 settings dialog consolidates advanced provider/key/LoRA and JEV options; compact quick selection, user-controlled display preferences (no key persistence), live config/session analysis without model requests, explicit fallback selection without automatically re-sending. Hosted default is free router.
- R6 Wiki 119 attributed German mathematics articles live, actual search and existing provider controls checked. Seed JSONs served under /codecompass/wiki/current/; full category-dump import is separate on Framework and must be checksum-verified before publication.

R9, 27 Dec: backend-only participant access; existing R8 viewer unchanged. Tests cover new roleless subjects, shared inference quota and revocation for all three routes, anonymous/wrong-origin denial, and admin isolation. The existing realm self-registration setting is enabled. No Keycloak realm permissions or total budget were changed.

R10: web-only level-guided learning extension. Five source-grounded entries in total (DepthBounds maximum, HasLargeSplit.mono, gaussianMonomial, IsCarriedBy, riemannHypothesis), level-specific L1–L5 introductions, three agent steps and quiz. Other entries use clearly marked index-text/linked-reference learning plans and domain exercises; no claim of independently verified proofs or full-corpus fine-tuning. Actual public Chromium mobile and desktop tests passed. R9 gateway unchanged; status analysis now explicitly lists the authenticated guest inference routes.

### R12 browser-origin regression (2026-12-27)

Firefox sends an invalid Origin with an explicit no-referrer policy for
these same-origin Community POST requests. The gateway correctly rejected
those requests with origin_denied. The browser now uses same-origin
referrer policy only for same-origin shared Chat, Fish, JEV and profile
POSTs. Direct BYOK remains no-referrer; the gateway continues checking
the exact Origin and authenticated roles on every request.
No caller-supplied Origin workaround or server-side exception.
Shared chat distinguishes provider errors, login/role/Origin and
participant limit refusals; only an actual provider failure may select
the preconfigured alternative, with no automatic resend.

Chromium and Firefox mobile-viewport candidate and live UI requests
without a real cookie now pass Origin and receive 401 login_required.
The real roleless Keycloak guest Firefox Budget DeepSeek response was
HTTP 200. OpenRouter free router returned upstream 502; Gemma and GLM
free returned upstream 429. These are provider availability failures,
not role/Origin failures or paid automatic fallback.
R12 web image codecompass-origin:20261227-r12; API R9, Wiki R11 full
index, Meet and Keycloak unchanged. Rollback web only to
codecompass-fullwiki:20261227-r11. The admin page is served by the API;
apply explicit same-origin referrer policy for its POST in the next
API-only release rather than invalidating active sessions for this fix.

### R13 Wiki selection (2026-12-27)

The previous two-reference limit was invisible and caused the third article
(e.g. Summe) to look broken. API routes allow up to five selected Wikipedia
references; the small browser model retains two. The count, capacity reason
and one-click clear are visible; switching to Browser with a larger selection
requires explicitly removing references before sending. No silently dropped
references, no increased source character budget, no new API calls.

Candidate verified with the actual 19,287-article index on Chromium desktop
and mobile (390 px) and Firefox mobile viewport: Summe as the third source,
five transmitted citation labels with a simulated provider, sixth-source limit,
replace, browser-mode limit and clear. Build checked. Web-only image
codecompass-wiki-selection:20261227-r13, rollback codecompass-origin:20261227-r12;
unchanged API R9, wiki data, Meet and Keycloak. Public HTTPS returned the exact
R13 SHA256 7296f964562ae6666fe5deaf5ce310d9b1c4329302e367e003c5e3b4430fce6d.

### R14 Interactive 3D learning journey (2026-12-27)

API selections now permit twenty Wiki articles; the browser model retains two.
The outgoing source budget grows to 4800 characters, with shorter balanced
excerpts at larger selection counts and explicit citations. Shared requests
retain every selected reference, trim prior draft/contributions before the
9500-byte client reservation boundary, enforce a 16000-byte JSON request body,
and fail clearly rather than removing selected references. Existing gateway
10000-byte message cap, prices and participant/global quotas are unchanged.

The Wiki article and Lean analysis/guide have an explicit 3D learning-lab
action. The chosen character narrates three steps, with level-dependent hints,
interactive mathematically projected function graphs, rotation, click/slider
measurement and quiz recorded in the existing learning profile. Supported
examples: addition, the Gaussian monomial discrete j=0/1 curves, numerical
Riemann zeta, a monotonic threshold analogy, and clearly labeled general
quadratic fallback. These are didactic examples, not proof or general
formula extraction. The selected measurement is attached only to an explicit
chat request; no additional provider call is started by the graph. Narration
uses the existing chosen voice and fallback.

Candidate verified Chromium mobile/desktop and Firefox mobile with actual
19,287-article index, desktop 20 selections including Summe, outgoing simulated
provider labels, selected Infinity, x+1 measurement and quiz, browser cap.
Shared remote context unit test verifies all 20 sources kept, prior draft
clipping and hard byte limit without network calls. R14 generated SHA256
f4efb09707e5253b41b57b7e10169b89c3d4949ebede97586536642aacef10cd verified
public HTTPS; web image codecompass-journey:20261227-r14, rollback R13.
API R9 and full Wiki unchanged.

### R15 Existing Ananta SSO session handoff (2026-12-27)

Meet and CodeCompass use the same Keycloak realm but separate application
sessions. The viewer now attempts one bounded hidden `prompt=none` PKCE
flow when the shared route lacks its own cookie. The callback validates a
single-use state and its separate HttpOnly cookie, performs the existing
server-side token exchange/introspection and sets only the same HttpOnly
CodeCompass session cookie. Anonymous visitors remain anonymous without a
redirect or forced login. Interactive login remains available and returns
to the same allowlisted viewer hash. The viewer CSP permits frames only to
its own origin and the exact Keycloak origin; frame-ancestors remains none.
No Meet tokens, passwords, model API keys, role or budget changes, and no
automatic inference.

19 gateway/SSO tests passed including mismatch, replay, unauthenticated
prompt=none, external redirect rejection and explicit PKCE. Real public
Chromium and Firefox: two synthetic roleless Keycloak users logged in only
to Meet first, CodeCompass viewer acquired its cookie without a second
login, preserved the selected hash and made zero paid calls. Anonymous
contexts remained anonymous. Both synthetic identities were removed.
R15 web and API health verified; exact public HTML SHA256
1bfaf53d18b1b354c334813f5233d6bb824b92049c035d627ec786f1867446e3.
Images codecompass-sso-api:20261227-r15 and codecompass-sso-web:20261227-r15.
Rollback web R14, API R9; consistent SQLite backup /opt/ananta/codecompass/rollback/r15-sso/gateway.sqlite3 integrity ok.
Meet and Keycloak containers unchanged.

### R16 Expanded source-linked 3D learning experiments (2026-12-27)

14 topic-matched examples plus one explicitly labeled generic fallback.
Ten new examples (difference, product, absolute distance, sine phase,
exponential base, derivative difference quotient, oriented integral,
complex magnitude, ratio, and discrete integer power). Explicit guided
before/after measurement with two visible points, mathematical narrative
and quiz; actual Wiki title, heading, revision and relation remain visible.
No unselected article excerpt is sent; no automatic API request or
provider/role/budget changes. Both browser models and API paths retained.
Numeric checks and exact source-revision/Integral (+2 → −2) plus Summe
measurements, quiz, 20-source desktop cap and mocked outgoing provider
payload passed Candidate Chromium mobile/desktop and Firefox mobile.
Web-only image codecompass-journey:20261227-r16
(09cadc96a496), exact HTML SHA256
a572b7ea31991f4277d8260f9b50a17302c1b0a98475edb3d33fd7775f4eb941.
R15 API, Keycloak and Meet IDs and data unchanged. Rollback uses
codecompass-sso-web:20261227-r15 and existing R15 API, web-only controlled
compose upgrade. No database changes.

### R17 Pair browser agents (2026-12-27)

Viewer-only R17 image codecompass-pair:20261227-r17 (e7d56ed10542),
public HTML SHA256
110c3275e61cabbe0e558523a8ff8fc6aaabc2adf29f23c74446b802d0e9e684.
API R15/Keycloak/Meet backend unchanged; rollback to R16 web.
Existing Meet R1e's explicit two-person authenticated encrypted membership
links the local viewer, not a Hub ticket. Consent, no model selection
unless explicit, local load button, bounded request/answer/nonce, visible
reported execution timing, manual generate and approve, no paid replacement.
Separate device acceptance remains open; same-machine Chromium + Firefox
transport and real receiver-side Qwen .6B tested locally, requester model
not loaded. Simple arithmetic correct 56.023 s, integral quality failed;
do not infer mathematical accuracy or speedup. See viewer/MEET.md.

R17b web-only CSP correction: actual public Firefox authenticated agent Pair
transport was established, but WASM blob fetch returned a network error
under the deployed R17 policy. Permit only blob: additionally in
connect-src (existing worker-src blob: and exact provider hosts retained).
Image codecompass-pair:20261227-r17b (a08f4b122a94), same HTML SHA as R17,
same API/Keycloak/Meet backend, public new CSP and health verified.
Public browser-local model rerun in progress; no quality or physical-device
claim from the failed first public attempt.

Public R17b acceptance complete: real Chromium and Firefox with synthetic
roleless Keycloak identities in a randomly chosen private Pair, receiver-only
verified Qwen3 .6B loaded from local file under the corrected CSP, answer
1 + 1 = 2 (warm 63.520 s), encrypted returned answer after explicit
approval, both opt-in, remote revoke, host stop and leave, zero capture,
zero provider POST and zero page errors. Both temporary accounts removed.
Same host, independent browsers; separate physical devices not yet tested.

### R18: Prediction before measurement (27 Dec 2026)

Web-only release, based on previously validated R17b. Each of the 15 deterministic 3D experiments has a guided prediction before the actual before/after measurement. L1-L2 use directional change; L3-L5 use the signed difference with three distinct computed alternatives. Ananta, Infinity and Luna provide their own prompt framing and level-specific instructions. The actual values determine feedback; the original simulation, quiz, source evidence and explicit provider selection are preserved. No new model requests, generated code, cost or GPU access. This remains a didactic illustration, not an automated proof of a Lean lemma or a tailored lab for all wiki articles.

75 numerical variants checked and the existing actual-data mobile/desktop Chromium + mobile Firefox candidate regression passed, including wrong/correct predictions, measured signs, source linkage, reference limits and simulated provider payload.
Server web image codecompass-prediction:20261227-r18 (sha256:7dfc6247ef5b481d17de41e4d16bd201918e5c3112a6f5cd8622373c400bd0a8). Exact HTML SHA256 722f28016486253e44a004e482fbc5fe73503f01f2f02d03a8e326b3c39de4bd verified in server image and public HTTPS. API R15 and Meet R1f IDs unchanged; both healthy. Rollback web only to codecompass-pair:20261227-r17b through existing compose, no API or Meet restart.

Public HTTPS browser run logged all three assertions PASS (Chromium 390 and 1320, Firefox 390), including wrong/correct prediction, real Wiki and simulation payload; no page errors, no actual provider calls. The outer command wrapper reported exit 1 after all three PASS lines without additional error text; candidate full browser run was clean exit 0. Server health and exact served hash rechecked.

### R19: Twelve source-linked 3D math experiments (27 Dec 2026)

Web-only release adds Logarithmus, 2×2 Determinante, Skalarprodukt, Euklidische Norm/Abstand, Satz des Pythagoras, Varianz (two equally weighted observations, population variance), independent-event Wahrscheinlichkeit, Bedingte Wahrscheinlichkeit with valid domains, Lineare Funktion, Quadratische Funktion, Kreissektor, and Wurzel. All are explicit constrained didactic formulas, never claims about the entirety of a Wikipedia article or a Lean proof. Exact article titles and revision links are provided from the existing 19,287-article server index. 27 experiment types including the clearly generic fallback, 135 numeric prediction variants; actual before/after, role/level prompts, source link and no paid calls. Candidate browser tests: Chromium390 four new source-linked experiments, Chromium1320 all twelve, Firefox390 four; all passed with no provider POST or page exceptions, including actual measurements and mobile width. Existing mathematical mapping and boundary tests passed.

Web image codecompass-labs:20261227-r19 (sha256:241f422955ed032ff37ff1016bdbdc35a9c8fb2bab345e68ecd9f61134215316), HTML SHA256 4d365fc1458cec7db414f440b67246f49b4162bd92510b073b8b2abf25433546. Rollback web only to codecompass-prediction:20261227-r18 via existing compose. API R15 and Meet R1f unchanged.

Public HTTPS R19: exact HTML hash rechecked, API and Meet healthy with unchanged IDs. Actual Chromium390, Chromium1320 and Firefox390 each passed four independent new Wiki-source-linked measurements and predictions, no external provider POST or page errors, clean exit 0.
