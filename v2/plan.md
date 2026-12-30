# Studio v2 handoff

Branch `studio-v2-phase1`, separate worktree. Base `62a9efc2f389898b4f66a203525a07c2d15f1a9a`. Every file lives under v2. The server, worker, dependencies, cache, private config, cookie, port and jobs are independent. Never read production runs or import v1 modules. No operations on the existing service. Use one low priority worker. Full VPS renders are limited to the Phase 1 Android pilot and one each for the two Phase 2 pilots. Android improvements use stills only.

## Output for phones

All videos, including previews, use portrait 9:16, 1080 × 1920 at 30 fps for Reels and Shorts. No landscape or square export mode. Compose for the phone from the start and keep essential type between y=200 and y=1600. Use the same portrait player on phones and laptops. Reject incompatible dimensions at export.

## Current checkpoint · Motion approval

Phase 1 is accepted as a pilot. Phase 2 is in review. The two authorized films have been encoded once each. The Android changes remain stills and a 12-second silent motion study only. Stop for owner approval of the motion study before a full Android render or advancement to the next phase. The owner delegated review of the two Phase 2 scripts. Normal scripts require owner approval.

Only the read-only v2 preview may be updated, to add the study and nine images. Leave owner login, queue and full rendering off the preview host. The eventual production app will be v2 alone. Keep v1 and its link intact until a separate cutover with backup, rollback, URL decision and explicit authorization. No Studio v1 imports, data paths, voice generation, legacy job conversion or recut loops in v2.

### Motion direction addendum

Study only movement and timing in the supplied 41.33 s, 30 fps reference. The private working samples use FFmpeg at 1 fps, plus 5 fps windows. At roughly 5–6 s one continuous subject changes representation. Near 10.4–12.2 s the moving counter is coupled to the distance covered. The later detail label follows the camera landing. Do not incorporate its footage, artwork, palette, text or layout.

- Carry one primary object across beats. A camera move needs a named target, purpose and exact quote from the approved line. Use the scene clock. Keep the title, lower caption rail and presenter outside camera transforms. No adjacent focus zooms. Inspect visible changes at least every 90 frames. Change perspective at the line boundary and let the result read.
- Configure presets in `motion/moves.json` in frames at 30 fps and select a move in each new directed scene. The focus zoom takes up to 1.8× over 21 frames, holds and returns over 18. Diagram dive takes 30 frames and reveals the label after landing. Morph unfolds over 24. Wipe takes 12 and crossfade takes 9. A slow reveal push reaches 1.25×. A synchronized count and gauge run 45–60 frames. Stamp dims the surface. Build follows phrase cues. Overlay brings the comparison into place.
- Keep scalable art in SVG. Verify zoom targets stay inside the viewport, on-screen type remains the same size and essential content remains in the safe zone. The actor should react to the reveal. A silent film uses the reading schedule for word highlighting. It has no measured speech onsets.
- Deliver the 360-frame Android motion excerpt, exactly 12 s, and before, peak and after stills for focus zoom, morph and count-up. Check the exported frames and mobile playback. The excerpt ends at the timing demonstration and has no sales ending. Complete shorts still end with the five-second invitation.
- This checkpoint is mandatory. Do not spend a full render on the new direction until the owner approves it.

### Progress by phase

| Phase | Verified | Open |
| --- | --- | --- |
| 1 · Foundation | Owner viewed Android. Isolated queue, silent export, private preview, automatic artwork checks and three stills | Original film remains a draft |
| 2 · Visuals | Two single exports, decoded and reviewed. Dynamic prop and environment trials. Presenter entrance measurements corrected. Motion study and nine decoded frames available in private preview | Creative scores below threshold. Awaiting owner review of the motion test |
| 3 · Authoring | Local prototypes for research, script editing, saved jobs, logo upload, scene feedback, bundles | End-to-end phone and desktop owner review and permission to expose editing |
| 4 · Quality | Ten lightweight contract checks, per-frame measurements, independent critique of each pilot, owner scoring form | Full suite authorization, human evaluation, uploaded logo, production release decision |

### Motion review evidence · 2026-12-30

- [Study contact sheet](review/motion-study.jpg) and private preview at `/v2/motion/`. Share the signed link with the owner only. The same preview still serves the original movie. No new full Android render.
- The excerpt passed 360 timeline and rendered layout checks. Decoded all 360 frames and compared nine samples against the original stills. No blank frames, longest low-change sequence 14 frames. H.264, 12.000 s, silent, portrait, 30 fps, BT.709 and yuv420p. Inspect the brief dark bezel halfway through the morph at 3.8 s. The 120 Hz example has an 8.3 ms refresh interval with 3.7 ms of the illustrative 12 ms task still to run.
- The private site passed automated Chromium checks at 390 and 1366 CSS pixels for sign-in, original and study playback, seek, download, nine full-size stills, artwork and logout. Device sizes were emulated. Owner controls remain local. The proof does not establish performance in installed social apps.
- Build passed. 38 Python and 13 Node tests passed. The ten brief tests use simulated agent replies and do not constitute ten film reviews. The frozen pilot still compiles to its original 1,625 frames. A separate dynamic art exercise passed 42 layout samples. V1 baseline and recheck both passed 189 Python and 124 Node tests. [Complete base diff path list](review/changed-files.txt).
- [Classification](review/classification.jpg) scored 3/5 on fun and sleekness. [Next-token prediction](review/language-model.jpg) scored 3/5 on fun and muted clarity. Both remain drafts. The independent assessments apply to the original exports. Subsequent changes to motion and acting have not been validated by new full renders.

## Current decisions

- Roman Hinglish first. Silent vertical H.264 at 1080 × 1920, 30 fps, yuv420p and BT.709. Use a 2.3 words/s default, never above 2.5. Rewrite excess content before rendering. Hard limit 75 seconds including the final 150 frames.
- The pilot script and the hook “Scroll atka. Kotlin ki galti ya aapki?” were approved in chat. The hook has seven words. No other text, branding or greeting in the opening. Charcoal workspace, ivory phone, amber trace. The illustrative case is a 12 ms task crossing the next refresh at 120 Hz. Distinguish a refresh interval from the scheduler's actual deadline. A retest shows the same work on a worker and the UI free sooner. Never call this a measured capture.
- The app name and existing listing were confirmed for now. Read them only from private v2 config. No QR or app screenshots. The owner can upload a default logo, override it per unapproved script or restore the default. Each job keeps an independent snapshot. Missing logo means an explicit draft placeholder. Make no course promises. Keep personal credentials and config outside Git.
- Codex directs supported motions and copy. Do not generate executable components during jobs. Data is schema checked twice with one validation retry. Only script approval is mandatory in normal use. This first pilot has an additional manual checkpoint for the three stills. One render and one review per job, preserve the draft and report findings. No automated recuts.
- Search the asset library first. A drawing agent produces original SVG and motion metadata. Test safety, geometry, parts and rendered bounds. An independent agent sees the actual rendered images, never the source. Require 4/5 in recognisability, style and phone readability. Two redraws with feedback, then a visibly labelled fallback. No operator asset review. Preserve versioned copies per job even after disable or delete.
- No paid services or heavy new dependencies without permission. No other heavy renders. Run all ten lightweight brief checks at each shared change. The other seven full video jobs wait for approval.

## Phases

1. Isolated app, project locks, deployment examples, contract, deterministic timing, visual system, export verification, dynamic assets and a minimal live director. Use saved research and an approved script for the Android pilot. Inspect the hook, diagnosis and result stills and stop before full render. After approval render once, inspect, report and wait. See [acceptance checks](PHASE1.md).
2. Broaden reusable actions, emotions, locations and diagrams. Include supporting characters. Validate topics 7 (class imbalance and a correct confusion matrix) and 3 (token generation through attention) after render authorization.
3. Add owner authoring for phone and laptop under the same prefix. Give the owner a New video form for a topic, brief, creative instructions and language. Support saving unfinished edits, selecting among three hooks, editing and approving the script, previewing and regenerating one scene, and explicitly rendering once. Preserve old versions. Keep the private review link read-only. Add live research, a writer, format A/B rationale and a fact/opinion/fiction ledger. Reuse the pilot file writers and add a download bundle. Keep the configured listing in the post. Show actual app assets only when supplied.
4. Enforce automated and perceptual checks. Code checks every frame, font and layout, pacing, meaningful changes and policy. A separate critic receives decoded stills and returns findings on that one movie. Human scores need at least four each for hook, curiosity, fun, accuracy, muted clarity, sleekness and an honest CTA. Run all ten end-to-end fixtures with permission. Return evidence and stop.

## Direction and review decisions

- Replace the director's fixed event spacing fraction with the reading schedule. The old fraction made a two-event opening impossible. Pass phrase starts, line duration and the actual maximum gap. Validate holds before rendering and reject overly long scripts before a Codex call. The original pilot keeps its approved direction.
- Keep the drawing agent and art approver separate. Neither controls script approval. The director chooses two distinct illustration briefs. An existing job keeps the exact approved layers.
- Add one independent film critic. It sees three decoded frames per scene, the lines, claim ledger and timing evidence. Require a frame number and scene ID for each issue. The critic can propose display copy changes. It cannot approve an edit, alter the approved opening, change the CTA or queue another cut. Reuse the saved assessment of the same video. Keep the human scorecard separate.
- Do not add an agent for deterministic scheduling, overflow detection, encoding, transcription or file exports. Code handles these. No voice provider or renderer is available to a preview session.

## Operating notes

The Phase 1 job is under `runtime/jobs/34a4b5e5187687065089ce5efae1820d` in the private worktree. It uses the saved writing and a live director response. Preview roles are selected by motion cues. The owner approved frame 15 for the hook, frame 831 for the miss and frame 1215 for the retest. All three matched byte for byte after the motion checks. A single 1625-frame render at 30 fps was authorized along with a private, read-only preview under /v2. New render jobs and editing remain locked on that link.

Self-review caught a mirrored duplicate in the opening phone feed. New director responses describe two separate illustration subjects. Each passes the artwork pipeline independently. The existing pilot uses the equivalent two briefs in `fixtures/gallery.json`. The saved plan and the pinned artwork must survive library changes. The service examples and rollback are in [deploy/README.md](deploy/README.md).

### Stills checkpoint, 2026-12-30

See [three stills](review/three-stills.jpg) and [changed paths](review/changed-files.txt). Both illustrations timed out on the first attempt and passed after retry. The automated art reviewer saw rendered poses at full and reduced size. Scores for recognition, style and phone readability were 5/4/5 for the mountains and 5/5/5 for the kayak. Neither used fallback art. View all three full-size PNGs in the private job directory.

| Check | Result |
| --- | --- |
| Isolated v2 tests | 13 Python and 4 Node passed, including ten brief contracts, redraw limit, version pinning and synthetic export metadata |
| Original v1 tests | 189 Python and 124 Node passed before and after, original checkout clean |
| Pilot previews | Three 1080 × 1920 PNGs checked at phone size. Authenticated Flask test client served all three and the library |
| Live asset review | Both illustrations independently approved. The new director brief fields also passed an offline contract test |
| Owner approval | The three stills were approved. The app ending stays a draft pending real artwork. Only the private preview is authorized. |

Each phase ends with test results, the diff against the base, an honest pass/fail table, available outputs and an approval stop. The v1 baseline is 189 Python and 124 Node tests passed. Repeat against the original checkout using isolated scratch space. The preview uses a transient web service and a reversible in-memory proxy change only. No changes to the v1 services or shared configuration files.

### Phase 1 film checkpoint, 2026-12-30

The authorized render produced one silent 54.167-second draft. Its private page includes playback, artwork, findings, the MP4, recording guide, captions, sources and post copy. The mobile and desktop preview is read-only. Script approval and all other changes are blocked on this service.

| Check | Outcome |
| --- | --- |
| Software | Pass. 25 Python and 6 Node tests in v2, including all ten brief contracts. Recompiled timeline identical. V1 passed 189 Python and 124 Node tests before and after. |
| Portal | Pass. Chromium at 390 and 1366 px played the pilot, sought to the end, opened artwork and signed out. All five downloaded files matched the originals byte for byte. No physical handset was used. |
| Encoding and timing | Pass. 1,625 frames at 30 fps, H.264 1080 × 1920, yuv420p, BT.709, no audio. The last 150 frames show the draft invitation. Nine recording lines and 41 caption groups share the scene clock. |
| Frame checks | Pass for measured regions. No blank frames. Longest low-change interval 46 frames. The pixel threshold alone cannot confirm editorial pacing. |
| Artwork and delivery | Both reviewed assets are versioned. The app logo is still missing. Keep the placeholder and draft status. |
| Independent film critic | Below threshold. Accuracy and muted clarity scored 3/5. Hook, curiosity, fun, sleekness and CTA scored 4/5. Human review remains open. |

In the phone comparison the feeds catch up before the question ends. Hold the visible difference through the question. The illustrative retest needs expected and actual presentation markers before an on-time verdict. A 5 ms UI task alone cannot prove this. Identify 3.7 ms as remaining parse work and make the repeated recording explicit. These are review findings on the existing draft. Do not queue a replacement automatically.

### Owner workflow planned for Phase 3

Sign in as the owner from either device at /v2/. Start a video with a topic, brief, prompt and language. Save the draft on the server so it can be reopened from Jobs on the other device. Choose one of three openings, edit the script, preview the affected scene and approve the script for one render. For a completed job, start an editable revision that preserves the existing movie and pinned assets. A shared preview link must never grant owner permissions.

### Phase 2 decisions, 2026-12-30

The owner reviewed the Phase 1 MP4 and accepted the pilot. The original MP4 is frozen. New Android stills show the stalled phone held at the comparison, an explicit amount of parsing left, a second recording and illustrative expected and actual display events. The example treats expected and actual presentation as independent inputs.

Keep the opening for the title and the focal object. Use Bit in the comparison, diagnosis, fix and takeaway. Reserve the most detailed full-screen visuals for diagrams. The director chooses expressions and gestures and the scheduler avoids repeated pointing. Give the actor a measured area above the caption rail.

The owner delegated review for the two Phase 2 pilot scripts. Record the reviewer explicitly. Owner approval remains mandatory for new custom scripts. Do not let a model initiate a render, approve a script or modify an earlier film. Run preflight and fail on incomplete or overlapping samples before spending a render. Review the single resulting film. No recuts.

Use the local editor for logo uploads. Only the Phase 3 owner workspace may offer that control. The public preview snapshot remains read-only. The previous full-artwork requirement is superseded. Test script, selection and brand locking, mobile and desktop form use, raster validation and preview denial. Validate all ten brief contracts after shared changes.
