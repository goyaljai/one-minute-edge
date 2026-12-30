# Studio v2 handoff

Branch `studio-v2-phase1`, separate worktree. Base `62a9efc2f389898b4f66a203525a07c2d15f1a9a`. Every file lives under v2. The server, worker, dependencies, cache, private config, cookie, port and jobs are independent. Never import v1 modules or read v1 jobs. The owner authorized retiring v1 during the export queue. Use one low priority worker. Keep all work isolated in this worktree.

## Output for phones

All videos, including previews, use portrait 9:16, 1080 × 1920 at 30 fps for Reels and Shorts. No landscape or square export mode. Compose for the phone from the start and keep essential type between y=200 and y=1600. Use the same portrait player on phones and laptops. Reject incompatible dimensions at export.

## Current work · owner workflow and bilingual release tests

The owner approved the 12-second study and asked for Bit’s mouth to follow the head. The older phase checkpoints below are historical evidence. The following current decisions supersede any conflicting notes.

- Run through all remaining phases without another stop. Self-review and give status roughly once per minute. The test matrix is the ten developer briefs in **both** English and Roman Hinglish, twenty silent 9:16 exports. Use one limited, low-priority worker on the VPS. No concurrent movies or recuts. Reuse the owner-approved Android script. The independent script reviewer handles the rest.
- Owner jobs run automatically from Create video to silent playback, recording guide and five downloadable files. No required approval screen. Keep voluntary script and scene editing plus saved drafts and independent review. The owner records, merges and posts by hand. No automatic publishing or TTS. Pre-fill the app name and Play link on each form, save them per job, and keep the chosen link in post.txt.
- Keep the engine topic-independent. Fixtures belong to tests. Exercise a separate non-fixture owner brief. Changes to source contracts, prompts and components must pass the bilingual regression suite.
- Build on approved SVG asset generation. Add independently reviewed, reusable motion and diagram definitions, version pinning, disabled/deleted assets, bounded redraws and labelled fallbacks. Generate backgrounds by subject and location. Remove the universal foreground. Keep runtime execution restricted to validated drawing and motion operations.
- After local owner tests, serve private owner authoring under /v2 with a separate access boundary. Keep existing preview links read-only. V2 now runs as the only Studio. No secrets in source.
- The owner has not supplied a logo. Keep an explicit draft end card, the configured app name and Play Store action. No QR, course promises or made-up app artwork.

### Implementation and evidence · December 30

| Area | Implementation | Evidence and remaining checks |
| --- | --- | --- |
| Isolated portrait engine | Flask owner UI, queue, one limited worker, JSON contracts, Remotion, FFmpeg | Running privately. 66 Python and 23 JS checks passed. V1 passed 189 Python and 124 JS checks before and after. |
| Research and copy | Claim ledger, three hooks, writer, independent script check, copy edit if needed. The writer now supplies complete lines. Code groups captions. | 22 simulated owner paths cover both languages and an unrelated topic. A final independent editor can narrow disputed copy without changing evidence or timing. The corrected Hinglish phone script reached export. Verify remaining work in the live queue. |
| Motion | Ten presets, fixed typography, per-frame bounds, single and paired targets. Nine motion-study stills and a 12-second test. | Owner approved the study. The paired-target fix keeps both objects visible. Verify the subsequent movies on a phone. |
| Characters | Bit uses three Blender plate sequences with tracked faces, poses, timed holds, expression and gesture layers. Supporting presenters are vector characters. | Plate anchors checked for all 168 frames. New approved action data can retime or combine existing poses. New anatomical rigs still require a reviewed component. |
| Visual library | Props, environments, layered schematics and timed actions. Validate, rasterize, review independently, retry twice, then fall back. Job-local copies survive disable or deletion. | Real props, diagrams and scenery passed. Early custom gestures needed fallback. Review mirrored poses on the same side as playback. Inspect both endpoints of a layered replacement. The job page identifies substituted assets. Verify live gesture reuse and a state change in the queue. A technical rejection of valid state layers is eligible for one replacement before any render. Only three visual reviews are allowed. No code can be supplied by the drawing agent. |
| Owner access | Private sign-in, one-time device links, weekly usage, guide, one searchable My videos collection, progress, per-video app and logo, optional scene editing | Phone and laptop tests passed. Read-only preview is separate. Keep links, listings, access hashes, runtime and the account out of Git. |
| Export and review | Silent H.264, SRT, recording script, sources, post copy, single ZIP, per-frame checks, independent critic, owner scoring | Downloads verified on mobile and desktop layouts, including a separate owner brief. Draft means playable with unresolved review or branding. Inspect the remaining English and Hinglish outputs. Never claim a human score from a machine review. |
| Release | Standalone V2 services with a separate private owner route. | [Cutover and cleanup verified](review/cutover.md). V1 is offline. The persistent proxy and startup units passed validation. Reboot and physical-device testing remain unverified. |

Current counts come from the live job records. The table above records verification milestones. A passed unit test, a rendered draft, an editorial pass and release approval are different milestones.

### Correctness checks during the live queue

- The writer receives a safe planning estimate. Use measured pauses and integer frames to enforce the 8-second beat and 75-second film limits. Keep time for natural reading.
- Route display-only corrections to the director. The displayed demonstration must follow the final line, including any editorial revision. Preserve the original evidence ledger and reject added numerical outcomes.
- Keep both edges of an instrument visible during a close-up. Separate the observed presentation from a CPU time estimate and never infer a scheduler deadline from a refresh interval. A pre-retest illustration shows the compared objects. Timing cards come after the result. The isolated replay of the English trace passed 40 layout samples. This does not modify the original encoded film.
- Earlier films have review findings. Keep completed exports available in their original jobs. A good file and a good explanation require distinct checks.

- A comparison of two aspects of the same object uses one shared subject. Where the line describes a physical relationship, the director can select balance, pivot, resolution, projection or compensation. The renderer computes vector geometry. Conceptual angles are illustrative, not measurements. A private still test of this change passed 42 layout samples. It leaves the previously delivered single-export movie intact.
- Brief only gestures that the supplied clips can display. Pass key poses back to the choreographer with review feedback. Preserve full-size and phone-size visual review before reuse.
- Inspect the exact moving presenter bounds at each authored key pose. A gesture that previously stopped a job passed all 49 isolated layout samples after correcting the measurement. Inspect the exported frames again.
- When a wording repair fails, retain the original validated hooks and evidence. Request narrowly edited lines and require independent verification before direction. Respect the fixed CTA.
- Diagram previews show the starting layer and the complete build. In decoder examples, each row highlights a possible named continuation based on its own illustrative probabilities. Keep the combined remainder separate. Do not assign those percentages to attention input tokens.
- A comparison must retain both sides through the camera move. Use the director's two readings in the compare view. Limit numerical observations to the script. A contrast or pending inspection does not imply success. When a comparison lacks a drawing, two verbatim quoted phrases may stand in for the art. Never ask an illustrator to render speech or search tags inside an SVG.

### Owner release checklist
- Treat all jobs, including the bilingual suite, as the owner’s videos. One searchable library. Language is a property of a video. Keep earlier pilots in the archive with their original files. Show the active stage, queue order, artwork progress, render percentage and recovery status.
- Port the private usage meter and How to Use guide as independent v2 features. The web process reads a sanitized weekly snapshot only. Account credentials stay with the isolated worker.
- Preserve whole natural sentences before distributing words across caption groups. A corrected line must still pass the independent check. Recover in the same job from verified checkpoints. Never restart a completed encode. Keep a watchable draft for review findings.
- Check label geometry during camera moves in addition to the object at the center. Inspect the phone and desktop owner pages with real active, waiting and finished jobs.
- Test owner access, anonymous denial, private playback, seeking, companion downloads and recovery after restart. Monitor all twenty bilingual jobs and the owner’s additional drone brief. Check the artwork substitutions, recording guides, reviews and deliverables. The owner approved the production cutover. See [recovery instructions](deploy/README.md).

### Motion direction addendum

Study only movement and timing in the supplied 41.33 s, 30 fps reference. The private working samples use FFmpeg at 1 fps, plus 5 fps windows. At roughly 5–6 s one continuous subject changes representation. Near 10.4–12.2 s the moving counter is coupled to the distance covered. The later detail label follows the camera landing. Do not incorporate its footage, artwork, palette, text or layout.

- Carry one primary object across beats. A camera move needs a named target, purpose and exact quote from the approved line. Use the scene clock. Keep the title, lower caption rail and presenter outside camera transforms. No adjacent focus zooms. Inspect visible changes at least every 90 frames. Change perspective at the line boundary and let the result read.
- Configure presets in `motion/moves.json` in frames at 30 fps and select a move in each new directed scene. The focus zoom takes up to 1.8× over 21 frames, holds and returns over 18. Diagram dive takes 30 frames and reveals the label after landing. Morph unfolds over 24. Wipe takes 12 and crossfade takes 9. A slow reveal push reaches 1.25×. A synchronized count and gauge run 45–60 frames. Stamp dims the surface. Build follows phrase cues. Overlay brings the comparison into place.
- Keep scalable art in SVG. Verify zoom targets stay inside the viewport, on-screen type remains the same size and essential content remains in the safe zone. The actor should react to the reveal. A silent film uses the reading schedule for word highlighting. It has no measured speech onsets.
- Deliver the 360-frame Android motion excerpt, exactly 12 s, and before, peak and after stills for focus zoom, morph and count-up. Check the exported frames and mobile playback. The excerpt ends at the timing demonstration and has no sales ending. Complete shorts still end with the five-second invitation.
- This checkpoint passed. The approved motion direction carries into the Android film.

### Progress by phase

| Phase | Verified | Open |
| --- | --- | --- |
| 1 · Foundation | Owner viewed Android. Isolated queue, silent export, private preview, automatic artwork checks and three stills | Original film remains a draft |
| 2 · Visuals | Two single exports, decoded and reviewed. Dynamic prop and environment trials. Presenter entrance measurements corrected. Motion study and nine decoded frames available in private preview | Owner approved motion. Visor anchors checked over 168 plates. Some creative scores below threshold. Check the new renders |
| 3 · Authoring | Private owner enabled. Create video, optional editing, logo upload, per-job app fields, scene feedback and bundles. My videos, queue status, weekly allowance and guide live. Verified owner access, phone and desktop playback and five download hashes | Final owner retest after the suite |
| 4 · Quality | Twenty bilingual contract checks plus two unrelated briefs, per-frame measurements, independent critique of each pilot, owner scoring form | Authorized bilingual suite and separate owner request in progress. Human evaluation and logo still outstanding |

### Motion review evidence · 2026-12-30

- [Study contact sheet](review/motion-study.jpg) and private preview at `/v2/motion/`. Share the signed link with the owner only. The same preview still serves the original movie. No new full Android render.
- The excerpt passed 360 timeline and rendered layout checks. Decoded all 360 frames and compared nine samples against the original stills. No blank frames, longest low-change sequence 14 frames. H.264, 12.000 s, silent, portrait, 30 fps, BT.709 and yuv420p. Inspect the brief dark bezel halfway through the morph at 3.8 s. The 120 Hz example has an 8.3 ms refresh interval with 3.7 ms of the illustrative 12 ms task still to run.
- The private site passed automated Chromium checks at 390 and 1366 CSS pixels for sign-in, original and study playback, seek, download, nine full-size stills, artwork and logout. Device sizes were emulated. Owner controls remain local. The proof does not establish performance in installed social apps.
- Build passed. 38 Python and 13 Node tests passed. The ten brief tests use simulated agent replies and do not constitute ten film reviews. The frozen pilot still compiles to its original 1,625 frames. A separate dynamic art exercise passed 42 layout samples. V1 baseline and recheck both passed 189 Python and 124 Node tests. [Complete base diff path list](review/changed-files.txt).
- [Classification](review/classification.jpg) scored 3/5 on fun and sleekness. [Next-token prediction](review/language-model.jpg) scored 3/5 on fun and muted clarity. Both remain drafts. The independent assessments apply to the original exports. Subsequent changes to motion and acting have not been validated by new full renders.

## Approved visual acceptance update

The owner authorized independent preview review before encoding and a fresh corrected edition for every completed draft after fixes are tested. Original files remain downloadable. Corrections use the same job ID in a separate edition directory and run after the original queue. They do not create duplicate cards in My videos.

- Check real rendered preview sequences for the hook, cause, action, result, comparison, captions, presenter and CTA.
- The separate critic scores each dimension and supplies scene-specific findings. The director can revise affected visual direction twice before encoding. Check corrected previews for bounds and meaning again.
- A repair may revise up to two existing artwork slots. Each replacement passes the independent art reviewer and keeps the character or object identity. Failed artwork or layout restores the last technically valid snapshot. A reviewer timeout retries the same pixels once. Never count it as an aesthetic rejection.
- Keep sourced speech and timing pinned. Never invent evidence to satisfy a review. Preserve the last technically valid preview if a revision fails.
- Export one MP4 per edition and review the decoded frames. Unresolved visual findings remain visible. An app logo placeholder is a distinct branding issue.
- Validate cache invalidation, bounded repairs, rollback, original preservation, private access, both languages and the full topic suite before acceptance.
- Completion remains pending until the live outputs and corrected editions pass review. Passing tests alone does not approve a movie.

## Current decisions

- Roman Hinglish first. Silent vertical H.264 at 1080 × 1920, 30 fps, yuv420p and BT.709. Use a 2.3 words/s default, never above 2.5. Rewrite excess content before rendering. Hard limit 75 seconds including the final 150 frames.
- The pilot script and the hook “Scroll atka. Kotlin ki galti ya aapki?” were approved in chat. The hook has seven words. No other text, branding or greeting in the opening. Charcoal workspace, ivory phone, amber trace. The illustrative case is a 12 ms task crossing the next refresh at 120 Hz. Distinguish a refresh interval from the scheduler's actual deadline. A retest shows the same work on a worker and the UI free sooner. Never call this a measured capture.
- The app name and existing listing were confirmed for now. Read defaults from private V2 config and snapshot the form values per job. No QR or app screenshots. The owner can upload a default logo, override it per unapproved script or restore the default. Each job keeps an independent snapshot. Missing logo means an explicit draft placeholder. Make no course promises. Keep personal credentials and config outside Git.
- Codex directs supported motions and copy. Do not generate executable components during jobs. Data is schema checked twice with one validation retry. Independent script review runs automatically. The approved update above adds bounded preview repairs before each single export and preserves originals for authorized corrected editions.
- Search the asset library first. A drawing agent produces original SVG and motion metadata. Test safety, geometry, parts and rendered bounds. An independent agent sees the actual rendered images, never the source. Require 4/5 in recognisability, style and phone readability. Two redraws with feedback, then a visibly labelled fallback. No operator asset review. Preserve versioned copies per job even after disable or delete.
- No paid services or heavy new dependencies without permission. Run all twenty lightweight brief checks at each shared change. The twenty full bilingual test jobs are authorized.

## Original delivery phases and historical decisions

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
