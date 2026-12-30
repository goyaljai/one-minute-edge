# Studio V2 production cutover

Completed on 30 December 2026 UTC. The owner approved retiring V1 during the export queue. V2 keeps its original data, owner URL, credentials and job links. The private read-only pilot and motion study remain available. [Operations and recovery](../deploy/README.md) covers the installed services and proxy.

## Evidence

| Check | Result |
| --- | --- |
| Proxy persistence | Validated the mounted Caddyfile. The running configuration equals its adapted contents. All other sites matched the previous configuration. The Studio site's existing 404 fallback shares the new handlers' generated group number. |
| Access continuity | A device session issued before the change worked after it. Reuse of its pairing returned 401. Six anonymous owner resources returned 401 and an invalid CSRF request returned 403. Each portal rejected the other portal's session. |
| Navigation | A plain visit to `/v2/` opened the owner workspace for paired and unpaired browsers. The no-JavaScript fallback reached sign-in. Guide, library, search, filters, job pages, sign-out and a fresh three-field usage snapshot passed. |
| Media | Chromium at 390 and 1366 CSS pixels played and sought through an owner film, the pilot and the 12-second study. The owner MP4 and four companion download hashes matched local files. An HTTP 206 response matched bytes 37 through 1125 exactly. The study showed all nine full-size stills. |
| Worker continuity | The owner web, preview web and worker retained their process IDs through proxy reload, V1 removal and systemd daemon reload. A single V2 worker held the queue lock. No render was started as part of the cutover. |
| Next boot | All three same-name systemd definitions passed verification. An isolated offline check of the installed definitions and target links reported all three enabled. Existing transient definitions remain active until released. No host reboot was performed during exports. |
| V1 retirement | Both V1 services stopped, disabled and removed. No listener remained on the V1 port. The former root, trailing-slash and library paths returned 404. |

## Storage removed

| Confirmed V1 content | Allocated bytes |
| --- | ---: |
| Deployed application, dependencies and builds | 3,479,420,928 |
| 40 runs containing 62 generated MP4s | 504,434,688 |
| Generated demos and synthetic voice and review tests, including four MP4s | 47,751,168 |
| Two speech model caches | 5,224,116,224 |
| Obsolete units and runtime markers | 16,384 |
| **Total** | **9,255,739,392** |

Available space increased by **9,255,731,200 bytes (8.62 GiB)** during removal. The small difference includes concurrent filesystem activity. The original source checkout, historical V2 records and backup, the reference audio and transcript, account state, credentials, private settings and a separate Python installation were preserved. The V2 runtime and owner collection were left in place. Browser dimensions were emulated. A physical-device test and a real reboot were outside this live verification.
