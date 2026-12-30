# One-Minute Edge

**Turn a technical question into a short explainer ready for your voice-over.** Give Studio a topic and watch the agents build a silent vertical MP4 with captions. A script critic checks the claim and the visual renderer stages the demonstration.

The [Reel and landscape renderer](visual/README.md) uses Remotion, local artwork and the same timed storyboard. [Studio v2 direction](docs/STUDIO-V2.md) covers the connected demonstration, result timing, Bit performance and caption treatment. The [Blender expansion plan](docs/STUDIO-V2-BLENDER-PLAN.md) records the set and prop work, including visual acceptance gates. The earlier [voice production workflow](narration/README.md) is retained for historical runs; new jobs do not generate speech.

<p align="center">
  <img src="docs/opening.jpg" width="245" alt="Bit points at a green completion alert alongside the actual and estimated training times">
  <img src="docs/payoff.jpg" width="245" alt="A duplicate run ID reveals a missing configuration">
  <img src="docs/drone.jpg" width="245" alt="Drone rotor directions and reaction torque illustrated with a moving 3D model">
</p>

The first two frames come from an episode about a batch of fine-tuning experiments. A green completion alert arrived after **2h 12m** against an **8–12h** estimate. The video shows how to check the log and why counting rows alone can miss a duplicate. The drone frame comes from a visual test.

## What happens after you enter a topic

1. **Research and script.** Specialists build a claim ledger, choose a hook and check the spoken answer independently of the visuals. A cold viewer tests whether the title works on its own.
2. **Recording timeline.** Studio gives each line a human reading slot and marks these timings as estimates. The export includes captions and a line-by-line recording guide; no TTS or MP3 is produced.
3. **Animation.** Remotion composes the scenes, typography, diagrams and subtitles. Blender supplies Bit's reusable 3D poses and physical props. Nunito 800 is bundled for headless rendering.
4. **Review.** FFmpeg encodes a video-only MP4. The worker decodes every frame, checks for blank frames and validates the ending QR. The user's later voice-over is outside this review.
5. **Delivery.** The browser shows the silent MP4, recording guide, subtitles and visual evidence. Existing voiced cuts can be exported again at a slower picture and caption pace without regenerating speech.

Agent prompt filenames end in `.v1.txt` because the current JSON handoff contract is version 1. The worker loads these files directly; the suffix does not denote a separate, older prompt set.

## Create an episode

Enter a brief in Studio. Select **Instagram Reel** for the 1080 × 1920 renderer, choose English or Hinglish captions, then select **Create video**. Open **Recent runs** to follow production. Download the silent MP4 and recording guide, record your narration, and merge it in your video editor. The timing guide is approximate because no microphone recording was supplied to Studio.

Studio aims for a concise explanation. Silent episodes may run up to 75 seconds when the script needs natural reading time; the generated-speech path for older jobs retains its 60-second limit. Rebuild the Remotion bundle with `node subtitles/build.mjs visual-bundle` whenever the visual source changes before restarting the worker.

The library uses `GET /api/jobs?view=episodes`. It groups revisions by their source and keeps the most recent playable version visible while another is in progress. The existing jobs endpoint still lists every run. Optional private `library.json` in the Studio data directory accepts `order` and `hidden` arrays of root run IDs. These only affect the library. New projects appear automatically.

Studio renders one episode at a time. A queued episode has a **Run next** control that moves it ahead of ordinary queued work after the active job reaches its next worker slot. Other jobs stay saved and resume afterward.

## Try the subtitle renderer

Use Node 20, Python 3.12 and a Linux environment with Chromium dependencies. This test requires no model weights or agent credentials.

```bash
npm ci
node subtitles/build.mjs
PLAYWRIGHT_BROWSERS_PATH=0 node_modules/.bin/playwright install --only-shell chromium
ln -sfn "$(find node_modules/playwright-core/.local-browsers -name chrome-headless-shell -type f -printf '%h
' | head -1)" chromium
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
node --test subtitles/test.mjs
.venv/bin/python subtitles/test_render.py
```

The headless test checks portrait, landscape, square and Studio's 720×1280 export size. It verifies the order of word highlights and compares pixels across repeated renders. The [subtitle settings](subtitles/settings.mjs) control typography, color, placement and animation. The [timing module](subtitles/timing.mjs) supports word timestamps and sentence-level fallback.

## Run the studio

The full worker needs a provisioned machine. The tested deployment uses Ubuntu 24.04, FFmpeg, Blender 4.3.2, Python 3.12, Node 20 and the Codex CLI. Install the system fonts in `fonts-dejavu-core` and the Chromium libraries. Set `BLENDER` to the Blender executable if needed.

```bash
./provision.sh
.venv/bin/python -m unittest test_studio
```

Provisioning builds the renderer and renders the local rig. It does not download speech or recognition models. The contract suite runs after asset generation.

Before running a production job, configure these dependencies.

- Authenticate the service account with the Codex CLI. The [worker](worker.py) selects the model and effort for each agent. Check that your account has access to the configured model.

The [web service](edge-studio.service) and [worker service](edge-worker.service) are deployment examples. Set the paths, bind address and service account for your machine. Give the worker write access to the data directory and `models/runtime`. Serve the portal through an HTTPS reverse proxy. Generate a random private access key in the data directory's `access` file, with permissions 0600. Use it as the URL fragment for the first visit. The browser exchanges it for a secure session cookie.

To open Studio on another device, use **Open on phone** in an authenticated browser. It creates a single-use link valid for 24 hours and establishes a 30-day session on the new device. The URL fragment is exchanged in the browser and is not sent as part of the initial page request. Device-link tokens are stored as hashes in the private data directory; they are consumed on first use. A plain Studio URL on a new device cannot access private runs until that device has paired.

The worker processes one job at a time. The configured budget is 45 minutes per production attempt. A download starts a 24-hour retention period. Keep the deployment URL, credentials and production data private.

For an existing voiced Reel, select **Create slower silent version** on the run page. Studio retains the picture and captions, lengthens them together where the runtime permits, and removes the audio track. It creates a linked run, so the earlier cut remains available.

On a finished Reel, **Match the opening to this topic** applies the current portrait library to the opening while retaining the reviewed audio and scene choices. The authenticated visual endpoint accepts `{"refresh_theme":true}`. The new cut must pass review before it replaces the playable version in the library.

## Limitations

- New episodes export as 9:16 H.264 without an audio stream. The standalone subtitle renderer also supports square and landscape compositions.
- Caption times for new silent episodes are estimated. Check the combined audio and video yourself after recording.
- The scene library supports a limited set of objects and physical demonstrations. A presenter can carry a new topic when there is no suitable prop.
- The reviewer uses sampled frames and audio excerpts. Review the full video before publishing.

The repository contains the studio source and selected demonstration images. Model weights, voice recordings, private runs and credentials stay local. Check the upstream model and voice terms for your intended use.
