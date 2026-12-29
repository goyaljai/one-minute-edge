# Studio v2 production direction

V2 improves the existing Remotion composition. It uses the same speech providers,
measured word clock, encoded audio, worker queue and review/repair loop.

## Five production changes

1. Connected demonstrations: the director explicitly marks a true causal flow
   `scene.connected: true`. The adapter stores `diagram.connected`. `ProcessStage`
   stages the measured steps, retains earlier evidence and moves a signal along
   the connecting path. Contrasts, backward traces, questions and row replacements
   keep their specialized renderer. No topic-name rules select this behavior.
2. Result readability: `direction.mjs` reads existing action/result cues. A short
   result can receive a 12–24 frame post-line pause through the existing audio
   pacing adapter, within the episode's supported duration (75 seconds for new silent cuts, 60 for older voiced cuts). Recorded words are never moved
   independently of audio. A repair that changes cues is re-evaluated on render.
3. Bit's presentation: one anticipatory point per teaching shot, toward the
   diagram, followed by a quiet reading pose. Speech still drives mouth shapes.
   The versioned directed pointing sequence adds eye gaze and preserves the old
   animations for historical plans. No wall clock or random animation is used.
4. Depth: layered, filled process surfaces, consistent contact shadows and a
   restrained result emphasis. Demonstration cameras stay locked while reading.
   Physical flight and request/response diagrams retain their own mechanics.
5. Typography: local Nunito, a larger teaching area, separate caption/presenter
   lanes, warm caption surfaces and emphasis on selected recorded cue words.
   The title-only opening and configured closing invitation have no subtitle box.

The portrait proof layouts now include a larger flight close-up and a source
trace that retains both the old and current document values. The source route
reveals on the recorded cue. A detail shot uses a tighter static background
crop; it does not add continuous camera movement. These changes apply only to
`productionVersion: 2`.

The drone mechanism is a versioned, text-free Blender Cycles prop with matched
side and top views. Remotion still drives rotor rotation, motor emphasis and
flight motion. Its editable `.blend`, Python source, transparent WebP exports and
hash manifest are in `visual/blender` and `visual/assets`; run
`node visual/blender/build-quad.mjs --manifest-only` to validate them. The
industrial shot passed an independent 6.3-second motion review at phone size.
The trace layout preserves its identity across visual repairs when the spoken
scene is unchanged, so rewriting diagram labels cannot silently replace the
source investigation with a generic process board.

Text transformations keep one source and output identity across shots while
allowing a different verbatim excerpt for each close-up. Artist preflight and
visual review require a completed output after an input and action. A measured
press stays visible; a later idle control may be retired to make room for the
result. Missing proof blocks approval rather than passing a labeled expectation
as an actual result.
When a shot has timed setup states and then a saved-text input, Remotion holds
the diagram until the recorded input cue and switches to the source close-up.
This keeps prerequisites such as connection switches visible before the input.
For a timed output, the diagram holds the pending state until the spoken reveal;
the result close-up then yields to a separately timed comparison or failure
branch. The source excerpt and illustrative output remain distinct in the
comparison view.
The source close-up appears without an empty transition frame, its heading
waits for the evidence cue, and a prior setup condition remains visible as a
small context label. A result close-up can show the illustrative output beside
the expected value, so the proof survives the reveal instead of disappearing
behind a single card.

The audio QA distinguishes a planned result hold from an accidental dropout
only when the silent interval straddles that hold, stays short, and borders the
measured speech. The reviewer still reports the hold. If a critic rejects a
scoped narration change but omits machine-readable replacement lines, the
audio writer receives only the flagged lines and the critic must approve the
new wording before speech synthesis.

## Versioning and rollout

The schema remains `version: 1`; the additive `productionVersion: 2` identifies
presentation behavior. Older plans omit it and retain their original renderer.
Private `visual-policy.json` currently selects `productionVersion: 2` for new
Reels. Historical plans retain their recorded version. No database migration
or dependency upgrade is required.

`POST /api/jobs/<id>/visual` with `{"production_version":2}` creates a linked v2
cut from verified recorded speech. Repeated requests reuse the same live revision.
The original stays playable. Studio exposes this as **Create Studio v2 version**.
Agent-generated visual repairs may set `connected: true`; all other evidence,
timing and claim validations still apply. Normal repairs preserve the version.

## Verification

Run `node --test visual/tests/*.test.mjs subtitles/test.mjs` and
`.venv/bin/python -m unittest test_studio`. Build with
`node subtitles/build.mjs <bundle-directory>`.

Build directed mascot assets with `node visual/blender/build-directed.mjs`.
The result includes a separate manifest and 48 transparent WebP frames.
It requires the existing Blender executable, uses Eevee on one CPU thread,
and does not overwrite the legacy poses.

The release pilots are drone, RAG and on-device AI. Check opening frames,
pre-action/result boundaries, full motion, spoken audio, captions, mascot gaze,
phone-size readability and closing QR. Technical checks alone do not approve
visual quality. Retain a draft if an independent review finds a material defect.
For backward compatibility, render a legacy plan through the previous and
current bundles and compare decoded still pixels. The sampled RAG legacy frame
remained pixel identical after the V2-only depth/layout change.

The Studio header reads the signed-in Codex account's rolling weekly allowance
through the local Codex app-server. It shows only the percentage remaining and
reset time. If the account does not expose that window, the header says
"Unavailable"; it never substitutes an estimated video count. The endpoint
requires the existing Studio session and caches the result for two minutes.
