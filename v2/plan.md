# Studio v2 completion plan

Updated 2026-12-30. This replaces the historical phase diary. Studio v2 is the sole live Studio. Work stays under `v2/`; the original Studio and historical films are outside this task.

## Product contract

- A new brief produces a source-backed, topic-faithful, silent portrait MP4, captions, recording guide, sources and post copy. The owner records and merges voice later.
- English and Roman Hinglish are selectable. The video lasts at most 75 seconds at 1080×1920, 30 fps, H.264, yuv420p and bt709. The CTA occupies the final five seconds.
- The first two seconds show one strong idea with at most seven words. The opening question is answered before the CTA. A concrete example must serve the submitted topic rather than replace it.
- The configured app name, Play Store listing and pinned owner logo appear in the CTA. No invented course promise, scarcity, job threat or metric.
- One render follows a bounded independent preview review. Failed scene repairs stay visible as findings. A corrected edition keeps the original downloadable and uses one fresh render after the original queue.
- A first export with findings is a playable draft. One corrected export follows after the originals. The second export is the final deliverable even if findings remain: show `Final · review notes`, preserve the findings, switch the stable link, and retire superseded media. A fully passing export may show Approved. Never start a third automatic export.

## Current checkpoint

- At the 10:41 UTC checkpoint, 7 of 21 retained original and verification jobs were playable; one ML-accuracy job was in preview and 13 were queued. Seven corrected editions were queued behind originals. Four older broad-topic drafts were replaced with fresh jobs after the independent scope audit found their scripts had drifted. Counts change as the worker runs.
- The owner logo is now the Studio default and is pinned to 20 safe unfinished jobs. The currently active job was locked; its future correction can inherit the default.
- The code is on `studio-v2-phase1`. The artwork timeout fix passes 78 Python and 23 JavaScript tests, including provider recovery, queue order, preserved visual repair rounds and rollback of a partially replaced asset. The live videos have not all passed human-quality review.
- The active ML-accuracy job spent three 240-second Codex timeouts on its first illustration because the asset loop treated an unavailable service as a rejected drawing. That specific slot already has a labelled fallback. The fix separates service timeouts from visual reviews, defers the job while other jobs run, preserves visual repair rounds and bounds a second provider failure to a labelled fallback. The existing encoded or in-flight output is immutable; its corrected edition must retry the missing art after the original queue.
- At 10:55 UTC, that ML-accuracy original completed as a playable draft. Its review found major mismatches between the illustrated envelope groups and the stated 95-to-5 example; the action artwork also used a labelled fallback. Its corrected edition is queued behind the 12 unfinished originals. The worker advanced to the next research job after the render.
- At 11:17 UTC, the English ML-accuracy original also completed as a playable draft. Two preview repair rounds could not make four decorative envelopes convey the stated confusion-matrix counts. Its correction is queued. An isolated, additive `classifier_single` visual contract now renders one model's four exact cells and computed rates; tests also cover an unrelated deployment-failure detector. Promote this change only after the current live writing job reaches a safe checkpoint, rebuild Remotion, and verify a fresh Studio-generated script selects the numeric instrument. The existing approved story scripts remain immutable.
- A confirmed topic-drift case exists: the five-years-of-experience Hinglish job retained its career title while research, outline and narration narrowed into a standalone Stripe retry tutorial. It is not an acceptable career film.
- Three unlinked pilots, two confirmed wrong-topic career jobs and one superseded career verification job were removed after checking queue references, reclaiming about 1.3 GiB. Four additional wrong-scope drafts and their queued visual-only corrections were removed after fresh replacements entered the suite. Completed jobs then had obsolete repair checkpoints and automatic preflight frames removed, reclaiming another 1.27 GiB. Final MP4 hashes and approvals passed for all eleven then-completed jobs; a sampled phone and desktop playback/download check passed. Future completed automatic jobs now run the same guarded cleanup.

## Remaining tasks, in order

Latest deployment: `81f63eb`, 84 Python and 26 JavaScript tests passing. First live correction `0866d8c9ec162eae46538e5170cb1d6e` finalized with visible review notes and automatically replaced its original. Stable playback returned 206, its recording guide returned 200, and superseded video/artwork were removed. No third export was queued. Three writer failures resumed once from saved checkpoints after the bounded timing-copy fix. Remaining queue output still requires monitoring; final delivery status does not imply every review score passed.

Mobile access correction: the owner service serves `.work/owner-web`, so restarting it without staging source left the phone UI behind the worker. `deploy/owner.py` now includes promotion and preview modules. Every owner rollout must stage the snapshot, compare served module/template hashes to source, then reload the service and run the real phone/desktop click-and-play check. List and video-page previews now use small authenticated WebPs with private caching. The 63 cached previews total 0.73 MiB versus 114.49 MiB of original PNGs. All 85 Python tests and live 390/1366 px navigation, playback, file-hash downloads and logout checks passed.

1. **Verify artwork timeout recovery live.** The worker advanced after the active job, loading the tested change. On the next actual provider timeout, confirm it pauses once while another job runs, never appears as a visual redraw, and produces a labelled fallback only after a second separate timeout. The queued ML correction must repair its inaccurate group illustration and the missing action art.
2. **Prove topic fit in real films.** The fresh career jobs must pass the independent scope gate and show a career hook, a relevant example, a career takeaway and the app CTA in their MP4s. Reject a technically sound but off-topic tutorial.
3. **Finish the single-worker queue.** Latest checkpoint: 18 originals exported as drafts; three writing jobs failed their bounded hook/sentence validation; 18 corrections exist, the first is rendering. Repair the shared writer by editing only invalid copy after bounded writer retries, then resume those three checkpoints once. Monitor genuine errors and provider outages; queue each newly verified draft once. Second exports are final deliverables with review notes, not necessarily independently approved films.
4. **Review actual output.** Inspect representative frames and each cited defect for every film. Verify claim sources, meaningful visual changes, Bit, caption safety, silent encoding, recording windows, logo and phone playback. Fix reusable defects in code or prompts, then recheck their affected editions. For numerical classification, confirm a fresh script uses the one-model matrix when it has one set of counts, and that its video shows the actual cell values rather than symbolic props.
5. **Finalize second exports and remove superseded media.** The owner clarified that one correction is the final deliverable. A second export with technical verification and matching review/approval hashes becomes the default under the stable job link. Fully passing films show Approved; others show Final · review notes. Studio deletes superseded original MP4s, stills and artwork while retaining script and review history. Reconciliation finishes interrupted finalization and cleanup without model calls. Tests cover passing and nonpassing finals, no third correction, interrupted cleanup and damaged media. Verify the first live final switches playback and preserves its review notes.
6. **Close acceptance and freeze.** Rerun the full suites after the last shared change, give an honest per-film table for the ten fixtures in both languages, confirm the owner portal and worker remain healthy without this session, update the guide and README, scan the public branch for credentials and push a clean `v2/` diff. Freeze only when real outputs support it.

## 1. Restore topic fidelity before visual production

- Add a schema-validated blind audience reading of the proposed opening, early problem, example and takeaway. It predicts the subject without seeing the owner's title. An independent scope critic compares that reading with the owner brief for each hook. The script reviewer cannot override a rejected hook.
- Compare that reading with the complete owner brief, including the title, notes and intended payoff. Permit surprising hooks and narrow examples when the bridge becomes clear by ten seconds and the takeaway returns to the submitted question. Never require literal title words or a fixed story template.
- When the fit fails, repair the outline and script together. If the research focus or evidence cannot support the owner's question, revisit research too. Preserve valid claims and source IDs; independently review each revision. Bound this to two repair attempts. A persistent mismatch stops before artwork with a specific finding.
- Persist the topic-fit result and its input digest under the job. Reject a stale cached result after script or brief changes. Existing completed jobs remain immutable.
- Test the actual wrong career script as a negative case, a career script with the retry example and clear bridge as a positive case, and legitimate curiosity openings in both languages. Exercise all ten fixtures through the new contract without hard-coded topic keywords.
- An isolated live agent test correctly read the original career script as a Stripe retry tutorial and rejected its topic fit. A revised opening and payoff were read as engineering judgment and passed topic fit, though the technical wording still required repair. This is gate evidence, not a finished MP4.
- A later live check caught a more subtle retry-focused hook that the first reviewer had approved. The separate scope critic rejected all three of its hooks and accepted the revised career-focused hook. A regression test now blocks a reviewer from overriding that negative scope verdict.
- Create a fresh career job through the normal Studio workflow after the gate passes. Preserve the old draft for comparison. Verify the first ten seconds, technical explanation, takeaway and CTA in its MP4.

## 2. Finish and review the live films

- Let the one worker finish all original jobs, then the corrected editions. Queue newly verified drafts automatically; never mutate an already encoded MP4.
- For each output check the saved approval, source ledger, actual decoded frames, frame dimensions and color, silent audio stream, caption and recording windows, CTA placement and logo, mobile playback and download.
- Inspect the critic's contact sheets and exact cited frames. Fix demonstrated generic renderer, art or review defects; do not mark an issue passed by changing only its score. A rejected corrected edition remains a draft with its finding.
- Confirm the logo renders in a corrected end card. The old videos with a logo-pending placeholder remain accessible.

## 3. Check the complete ingest and recovery path

- Trace new owner input through research, writing, approval, direction, asset review, preview review, render, verification, correction and download. The topic-drift defect is the first confirmed ingest gap.
- Test interrupted visual repair and recovery against the last approved preview. Any partially written asset or scene must roll back or resume safely; approval fingerprints must stay valid.
- Implemented a restart check that restores the archived approved preview when a repair was interrupted during file replacement. The focused test corrupts a scene, recovers it and checks the approval fingerprint again. Live interruption remains untested.
- Keep the correction queue idempotent, original-first, single-worker and bounded to one corrected edition per reviewed draft. An unavailable asset must be labelled and must not silently earn a passing score.
- Verify the owner form, language selector, app settings, logo upload, library controls, job search, status labels, phone playback and every download file.

## 4. Final acceptance and delivery

- Run 67+ Python and 23+ JavaScript tests after shared changes. Run the ten-topic contract suite in English and Hinglish. Run targeted real renders for any changed scene, prompt or pipeline behavior that tests cannot prove.
- Produce a per-video table of complete, draft or failed with concrete reasons. Human quality scores must be explicitly human; machine scores must be labelled machine. Do not claim all films pass while any finding remains.
- Check Git diff is confined to `v2/`, scan the public branch for credentials and private runtime files, commit and push the tested code. Update the owner guide and README with the final workflow and portal link.
- Keep the v2 worker and owner portal running after this session. Reclaim only stale scratch and superseded assets after confirming the retained original and corrected downloads.

## Review standard

The hard problem is preserving the owner's subject while choosing one teachable example. A title-only keyword check would reject good storytelling; a single model's confident approval let the wrong career film through. The blind reading and brief comparison must catch that failure without forcing every opening to explain itself in the first two seconds. Rerun the same tests on unrelated future-topic examples before calling the gate generic.
