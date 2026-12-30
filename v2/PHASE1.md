# Phase 1 acceptance plan

The delivery is a private rehearsal of the Android story. Only the approved pilot uses the renderer. The other nine briefs exercise input contracts. Codex directs the pilot, draws illustrations and independently reviews rendered artwork. Free-form writing and an editable script are scheduled for Phase 3. No v1 credentials, runtime modules, jobs or services are needed.

| Gate | Evidence required at handoff |
| --- | --- |
| Isolation | Clean base checkout. Only v2 paths added in the worktree. Before and after results for the same v1 Python and Node suites. Deny overlapping roots, symlinks and cross-app cookies. |
| Service boundary | Authenticated job creation, preview and download under /v2. One worker with an exclusive lock, low scheduling priority and memory cap. Reject render before approval or after approval inputs change. |
| Contract | All ten topic briefs validate. Three distinct candidate hooks. Validate strict scene records with source references and separate fact, opinion and fiction labels. Unknown components fail before rendering. |
| Time | One 30 fps clock. Default 2.3 words/second plus pauses, no line faster than 2.5. Four to eight seconds per middle beat. Reject over 2250 frames and return for rewriting. Last 150 frames reserved for the invitation. |
| Presentation | Hook visible by frame 15, no more than seven words. One focal action per beat, adjacent layouts differ. Check the diagram and character area separately from the captions. No cue gap above 90 frames. Verify images and captions against actual previews. |
| Encoding | One full render. Decode all frames. Exactly one silent H.264 video stream, 1080 × 1920, constant 30 fps, yuv420p, BT.709 primaries, transfer and matrix. No empty frames. |
| Delivery | Show a visibly labelled draft with the configured name and action, no QR or unsupported offer. Export a reviewed MP4 and pilot timing evidence. Human scores remain pending until supplied. |

## Design review

Use a versioned scene document with integer frame offsets as the shared contract for animation, captions and recording windows. The pilot uses saved research and the approved writing fixture. The director fixture is only for offline tests. The live job runs the director after script approval. It exercises the same approval boundary as the eventual writer. An invalid plan fails with the affected field. A failed review preserves the single movie and its findings. The approved handoff is a private, read-only preview of that one render.

The most likely errors are false precision in the trace, timing drift across outputs, and repair loops. Keep refresh intervals distinct from actual app deadlines, mark the simulated timings, compute all exports from the same clock and enforce one pass per job. Treat motion validation as supporting evidence. A blink cannot demonstrate that the viewer understands a cause.
