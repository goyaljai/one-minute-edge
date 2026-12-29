# One-Minute Edge

**Turn a technical question into a short, narrated explainer.** Give Studio a topic, choose a voice, and watch the agents build a vertical MP4. A script critic checks the claim, a director stages the demonstration, and a reviewer can request a second cut.

The [Reel and landscape renderer](visual/README.md) uses Remotion, local artwork and the same timed storyboard. [Studio v2 direction](docs/STUDIO-V2.md) covers the connected demonstration, result timing, Bit performance and caption treatment. The [Blender expansion plan](docs/STUDIO-V2-BLENDER-PLAN.md) records the set and prop work, including visual acceptance gates. The [voice production workflow](narration/README.md) adds per-project pronunciation controls, matched Hinglish auditions and a separate mastered recording.

<p align="center">
  <img src="docs/opening.jpg" width="245" alt="Bit points at a green completion alert alongside the actual and estimated training times">
  <img src="docs/payoff.jpg" width="245" alt="A duplicate run ID reveals a missing configuration">
  <img src="docs/drone.jpg" width="245" alt="Drone rotor directions and reaction torque illustrated with a moving 3D model">
</p>

The first two frames come from an episode about a batch of fine-tuning experiments. A green completion alert arrived after **2h 12m** against an **8–12h** estimate. The video shows how to check the log and why counting rows alone can miss a duplicate. The drone frame comes from a visual test.

## What happens after you enter a topic

1. **Research and script.** Specialists build a claim ledger, choose a hook and check the spoken answer independently of the visuals. A cold viewer tests whether the title works on its own.
2. **Narration.** English uses Eric through HeadTTS and Kokoro. Hinglish supports Rohit through Indic Parler-TTS and an optional IndicF5 setup. The worker checks recognition against the intended words and can rerecord individual lines.
3. **Animation.** Remotion composes the timed scenes, typography, diagrams and subtitles. Blender supplies Bit's reusable 3D poses and physical props. Word boundaries drive the highlights and visual cues; Nunito 800 is bundled for headless rendering.
4. **Review.** FFmpeg encodes the video. The worker decodes it, checks for blank frames and audio drift, and gives the reviewer timed images. A separate local audio model checks excerpts. A failed quality check can leave a labeled draft.
5. **Delivery.** The browser shows the selected cut, MP4 download, separate narration, subtitles and review evidence. A remake retains the source project for comparison.

Agent prompt filenames end in `.v1.txt` because the current JSON handoff contract is version 1. The worker loads these files directly; the suffix does not denote a separate, older prompt set.

## Create an episode

Enter a brief in Studio. Select **Instagram Reel** for the 1080 × 1920 renderer. New projects use **US English · Eric** by default. For Hinglish, choose **Rohit** or **IndicF5** and enable **Hinglish voice production** for mastered speech. Select **Create video**. Open **Recent runs** to follow production and download the selected MP4. A draft includes the review findings and retains its playback link.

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

Provisioning builds the renderer, downloads the English speech and recognition models, and renders the local rig. The contract suite runs after asset generation. One optional artifact test requires a complete local fixture with video, audio and the Blender file.

Before running a production job, configure these dependencies.

- Authenticate the service account with the Codex CLI. The [worker](worker.py) selects the model and effort for each agent. Check that your account has access to the configured model.
- Install a compatible [llama.cpp](https://github.com/ggml-org/llama.cpp) build with `llama-mtmd-cli` and the Qwen2.5-Omni-3B model and audio projector at the paths in [listening.py](listening.py). The final audio review requires both files.
- For Hinglish, install [faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) under `models/stt-mixed`. Set up Python 3.11 environments for the [Rohit](parler.py) and [IndicF5](indic.py) adapters. The tested Rohit environment uses Parler-TTS 0.2.2, Transformers 4.46.1 and PyTorch 2.6 CPU. The IndicF5 bridge uses Transformers 4.49.0, PyTorch 2.6 CPU and the [Hinglish TTS wrapper](https://github.com/harrrshall/hinglish-tts). Supply the upstream Hindi reference recording and transcript locally. Use the Studio setup form after accepting the relevant model terms.

The [web service](edge-studio.service) and [worker service](edge-worker.service) are deployment examples. Set the paths, bind address and service account for your machine. Give the worker write access to the data directory and `models/runtime`. Serve the portal through an HTTPS reverse proxy. Generate a random private access key in the data directory's `access` file, with permissions 0600. Use it as the URL fragment for the first visit. The browser exchanges it for a secure session cookie.

The worker processes one job at a time. The configured budget is 45 minutes per production attempt. A download starts a 24-hour retention period. Keep the deployment URL, credentials and production data private.

For an existing Hinglish Reel, open **Remake from the brief** and select **Remake in US English with Eric**. This creates a linked run with new narration and captions. The previous cut stays available during production. The authenticated remake endpoint accepts `{"language":"english"}` for a queued or completed visual job. Omitting the language on a completed job retains its voice.

On a finished Reel, **Match the opening to this topic** applies the current portrait library to the opening while retaining the reviewed audio and scene choices. The authenticated visual endpoint accepts `{"refresh_theme":true}`. The new cut must pass review before it replaces the playable version in the library.

## Limitations

- Full episodes currently export as 9:16 H.264/AAC. The standalone subtitle renderer also supports square and landscape compositions.
- Hinglish recognition can mishear technical terms. A failed pronunciation check requires a new recording or a clearly marked draft.
- The scene library supports a limited set of objects and physical demonstrations. A presenter can carry a new topic when there is no suitable prop.
- The reviewer uses sampled frames and audio excerpts. Review the full video before publishing.

The repository contains the studio source and selected demonstration images. Model weights, voice recordings, private runs and credentials stay local. Check the upstream model and voice terms for your intended use.
