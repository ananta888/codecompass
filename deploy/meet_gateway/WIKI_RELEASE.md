# Hosted mathematics Wikipedia index — R11

The 2026-12-01 German Wikipedia snapshot was verified and streamed using the
existing wiki/provision.py workflow. Selection is the mathematics category
and descendants to depth 10, not the entire German Wikipedia.
3,168,547 pages examined; 456 categories; 19,287 selected articles;
153,714 sections; 291,681 links. All 39 JSON shards had matching SHA-256,
correct article counts, revision URLs, attribution and CC BY-SA 4.0 licensing.
Raw dumps stay on the import machine; the production artifact contains
only the derived index (114 MiB) and built viewer, not source dumps or keys.

Use the documented viewer build, then layer the new index.html and gzip
plus the verified manifest.json and part-*.json files under /app/wiki/
onto the preceding web image. Keep the embedded seed as a fallback.
The existing web service serves the same /codecompass/wiki/current/ URL.
The portable .ccwiki reader from main 8446fa6 is included.
The browser's server index loads matching shards on demand; Wikipedia
context remains opt-in and does not prove a Lean theorem.

Deployment: codecompass-fullwiki:20261227-r11 (web only);
API remains codecompass-participants:20261227-r9. Roll back by choosing
codecompass-learning:20261227-r10 as CODECOMPASS_WEB_IMAGE and recreating
only codecompass-web with the existing Compose project. No changes to
Meet, Caddy, Keycloak, budgets or provider keys.

Acceptance: node check.mjs, 12 wiki unit tests, all 39 local and image
hashes, full manifest from public HTTPS, isolated Chromium 390 and
1320 pixels, Algebra, Gruppentheorie and Zeta-Funktion across shards
1, 12 and 37. Public app/API/Meet returned 200; no JS exceptions.
