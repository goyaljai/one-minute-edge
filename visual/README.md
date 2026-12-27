# Editorial and Reel rendering

The original portrait renderer remains the default. The optional `visual` form field accepts `editorial` (1280 × 720) or `reel` (1080 × 1920). Both use the same Remotion composition, 30 fps and one rendering worker. Build with `node subtitles/build.mjs visual-bundle` from the repository root. A separate bundle keeps the existing subtitle workflow available.

## From storyboard to delivery

- `plan.mjs` validates the scene, character, diagram, timing and frame size. It selects a setting from the spoken topic and the scene's purpose. It carries the storyboard's word boundaries into scene-local time. Controls, row updates and motor changes use the actual cue indices.
- `adapter.mjs` writes the versioned plan. The worker automatically accepts the plan and produces a low-resolution preview followed by the full MP4. From an existing cut, the format buttons reuse the recorded soundtrack and retain the original. The visual plan lets viewers change individual settings and render a new version.
- `Film.jsx` uses Remotion sequences, bundled Nunito, fixed portrait margins, the same illustrated Bit in all scenes and restrained camera motion. Bit is only present when the storyboard calls for a presenter. The optional Rive version requires the compiled asset and Rive runtime. See `bit/AGENTS.md` and `bit/scene.rml` for the source project. The illustrated sheet works offline.
- `graphics.jsx` renders the motor, lift, comparison and flow diagrams. Board rows and controls are independent of the background. `DESIGN.md` describes the visual language. All artwork is local and prepared for the target aspect ratio.
- `render.mjs` encodes H.264 and muxes the timed audio with FFmpeg as 48 kHz stereo AAC. `quality.py` decodes the MP4, counts frames, checks durations and audio, and exports the contact sheet for review. A long pause or clipping blocks release. The reviewer and speech evidence must also pass.
- `repair.mjs` validates a targeted scene revision. Independent headline and row cues allow the first result to appear before a later takeaway. The worker retries an invalid proposal once with the validation error. A second render reuses the audio. The review receives a sheet showing the frames immediately before and after each action.
- Reels pass the first two spoken lines to the feed reviewer. A short, approved closing challenge can accompany the user-supplied app descriptor. The optional `invitation` object contains `hook`, `app` and `language`. It is displayed only for a centered presenter in the conclusion.
- A visual defect triggers a targeted repair using the last rendered plan and the recorded mix. A second review checks actual transition frames. If it identifies new defects, Studio can schedule up to two follow-up jobs, keeping the last checked MP4 playable. Identical findings stop the loop. The project page links to the latest version. In the final ten minutes, an unresolved voice check can use the last complete recording to export a marked draft.
- `assets/manifest.json` records asset versions, dependencies and content hashes. Run `.venv/bin/python -m visual.registry` before deploying artwork. Keep the prior asset and assign a new version to changed artwork. Rive's optional runtime is included in the bundle.

## Reproduce the drone demonstration

Use an empty working directory with `presets/drone-story.json` copied to `story.json`. Generate speech through `media.narrate` with that story and directory. Run `node visual/demo.mjs DIRECTORY` to trim available quiet lead-ins to exactly 900 frames. The demo refuses to pad a short recording or cut speech. The landscape plan is saved as `plan.json`. For a Reel, change the plan dimensions to 1080 × 1920. Run `node visual/render.mjs DIRECTORY preview` and then `node visual/render.mjs DIRECTORY final`. Run `.venv/bin/python -m visual.quality DIRECTORY` for the decoded checks. The preset uses Eric in English. The standard Studio flow uses the selected voice.

Run `node --test visual/tests/plan.test.mjs subtitles/test.mjs` and `.venv/bin/python -m unittest test_studio` to check the adapter, captions and original pipeline.
