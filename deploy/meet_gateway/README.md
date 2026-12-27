# Meet CodeCompass gateway (Fish Audio release)

This is the deployment-specific first release of the requested API, not a local inference runtime.
It reuses the existing CodeCompass Angular viewer (including the Fish Audio UI from
0f40bb0/6958705), and the existing Meet Caddy and Keycloak realm.

- Public URL /codecompass/; API prefix /codecompass/api/.
- Dedicated Keycloak codecompass-browser confidential BFF client, S256 PKCE,
  exact callback /codecompass/api/auth/callback, codecompass-api audience,
  five API client roles. Session is opaque Secure/HttpOnly/SameSite=Lax and
  short-lived, access token never delivered to browser or persisted.
- /auth/login and /auth/session; /audio/speech accepts only the three allowed
  voice IDs and fish-audio/s3-pro:free, MP3 and bounded text and speed. Provider
  fixed, no redirect or paid fallback. Own keys remain in the browser tab as
  implemented by the viewer.
- Shared Fish default off until an OpenRouter key is installed and explicitly
  enabled via /admin/config. User role required; admin configuration and usage
  require admin role. API session introspection checks issuer, audience, azp,
  expiry and scoped roles. Owner cost ceilings: USD 1/day, USD 10/month, default
  USD 0.1/user/day and USD 0.3/group/day. SQLite atomic reservations enforce
  aggregate/user/group token-proxy (input bytes), requests, parallelism and
  cost ceilings. Shared speech scales observed upstream response time by
  configurable factor (default 5), within client time budget. No actual
  provider charges are allowed for this release.
- /profile?dataset=… persists allowlisted learning data per authenticated
  subject. This release's viewer keeps its existing local profile and does not
  yet synchronize it to this endpoint. Do not copy all browser storage.
- /admin/config, /admin/usage are administrator JSON endpoints; full admin
  UI, individual quota overrides and authenticated paid DeepSeek/OpenRouter/JEV
  chat/vision adapters are pending. JEV is a typed decision API, not a chat
  completion endpoint. Server secret mounts may hold these keys but no paid
  provider is enabled by their presence.
- Hosted mode disables the Dory local-server option; only browser Qwen or
  externally selected visitor APIs. CSP pins inline executable script hashes and
  blocks arbitrary/localhost endpoints. The static viewer is not embed-enabled;
  Meet sharing and synchronized presentation remain a separate milestone.

## Build and test

Use the known public Lean map/LoRA from the existing published artifact (extract
only the payload/adapter, never private content), or the documented Lean build
path in viewer/README.md. Build from the checked-out revision with `npm ci`,
`node check.mjs`, `npm run build -- MAP ADAPTER LABEL`. For the hosted artifact
add `<base href="/codecompass/"><meta name="cc-speech" content="session"><meta name="cc-hosted" content="true">` inside head. Keep this final HTML in an isolated
Docker build context alongside gateway.py, web.py and Dockerfile (no secrets).
Build locally in WSL. Run unit tests via `python3 -B -m unittest -v` in this
directory and the viewer Fish smoke test via documented Chromium/ffmpeg.
The smoke uses intercepted provider responses; it does not establish real
provider voice availability.

Deploy exact tested image on existing host using separate `docker compose -p codecompass`,
existing Caddy network, dedicated protected data and secret directories. Use
`provision_keycloak.py` only with authorized server-side access; it is scoped to
new CodeCompass clients, refuses drift, and never prints credentials. Assign
roles through the existing Keycloak admin to the verified intended accounts.
Secret files mounted read-only and readable only by the dedicated service UID:
keycloak-client.key, openrouter.key, deepseek.key, typesafe.key. Never transfer
credential material through GitHub, chat, logs or build context. Only available
provider keys are mounted; absent OpenRouter disables shared speech.
Use the separate Meet repo routing operator and protected backup after actual
upstream readiness. Record Caddy/Meet health before and after. No Meet restart
or GPU access. If endpoint fails, restore previous routing and stop only the
CodeCompass candidate services; preserve app data. Actual paid model adapters
must reserve the worst-case provider charge before any call and settle against
verified provider usage; no unknown-priced routes.

Coordination: https://github.com/ananta888/codecompass/issues/1
