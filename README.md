# One-Minute Edge · Studio V2

Turn a developer question into a **silent vertical video you can narrate yourself**. Studio researches the topic, writes a script in English or Roman Hinglish, animates the explanation and reviews the result. Download a captioned 1080 × 1920 MP4 at 30 fps, up to 75 seconds long, plus a timed recording guide, subtitles, sources and post copy.

**Start in [`v2/`](v2/) on the `studio-v2-phase1` branch.** The root-level `provision.sh` and Python entry points belong to an earlier version. Each V2 installation uses its own Codex account, Studio access key, job queue and artwork library. A fresh clone starts with an empty workspace.

## Run Studio V2 locally

### 1. Check the prerequisites

Use **x86-64 Linux**. The renderer expects Playwright’s Linux x64 Chromium headless shell. The clean-checkout test used Ubuntu 24.04, Python 3.12 with `venv`, Node.js 20.20.2 with npm, Git, FFmpeg and `ffprobe`. Bit’s pre-rendered animations are included, so the normal V2 build can run without installing Blender.

Install a compatible Codex CLI for the user who will run the worker. The test host had Codex CLI 0.180.0. Generating a video requires a signed-in account with available quota, web search for research, and image input for visual review.

### 2. Install and build

Run the following as your own user. If you already checked out this branch, start from `cd one-minute-edge/v2`.

```bash
git clone --depth 1 --single-branch --branch studio-v2-phase1 https://github.com/goyaljai/one-minute-edge.git
cd one-minute-edge/v2
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
npm ci
PLAYWRIGHT_BROWSERS_PATH="$PWD/.chromium" ./node_modules/.bin/playwright install --only-shell chromium
npm run build
```

Keep the browser in `v2/.chromium` so the [renderer](v2/motion/render.mjs) can find it. If Playwright reports missing Linux libraries, run `./node_modules/.bin/playwright install-deps chromium` on your machine. This may require administrator privileges.

### 3. Create private settings

Run this once from `v2/`. It creates a private `.env` with two independent random values and refuses to overwrite an existing file.

```bash
umask 077
.venv/bin/python - <<'PY'
from pathlib import Path
import secrets, shlex
with Path('.env').open('x') as f:
    print('STUDIO_V2_DATA=' + shlex.quote(str(Path('runtime').resolve())), file=f)
    print('STUDIO_V2_PORT=8473', file=f)
    print('STUDIO_V2_ACCESS=' + secrets.token_urlsafe(36), file=f)
    print('STUDIO_V2_SECRET=' + secrets.token_urlsafe(36), file=f)
PY
```

Open `v2/.env` privately. Use **`STUDIO_V2_ACCESS`** to sign in to the browser. Studio uses `STUDIO_V2_SECRET` internally to sign sessions. Keep both values, your Codex login and the `runtime/` directory private.

You can set an app name and Google Play listing per video or add defaults using [`.env.example`](v2/.env.example). If you move the checkout later, update the absolute `STUDIO_V2_DATA` path.

### 4. Start the web app and one worker

Open two terminals in the same `one-minute-edge/v2` directory, under the same local user.

**Terminal 1 — web app**

```bash
.venv/bin/python app.py
```

**Terminal 2 — Codex login and worker**

```bash
codex login
codex login status
.venv/bin/python worker.py
```

If already signed in, skip `codex login`. The [agent runner](v2/agent.py) defaults to `gpt-6.2-sol`. If your account needs a different compatible model, export `STUDIO_V2_MODEL` with its model ID in the worker terminal **before** starting Python. The worker reads that override from its process environment.

Open [Studio on this machine](http://127.0.0.1:8473/v2/) in Chromium and sign in with your Studio access key. Keep both processes running. The web app accepts briefs and the worker processes one video at a time. For remote access, use HTTPS and your own authenticated deployment. The [operations notes](v2/deploy/README.md) describe a specific hosted installation.

## Make your first video

1. Open **Logo** and upload your default artwork. Under **New video**, confirm your app name and Google Play link. The name appears on the end card and the listing goes into `post.txt`.
2. Try **“Why did search results go backwards?”** as the topic. In **Brief**, ask Studio to show two search requests returning out of order and how checking the latest request ID prevents stale results.
3. Choose **English** or **Hinglish · Roman**. Select **Save draft** to check local storage without starting a job. Choose **Create video** for automatic production or **Edit script first** to pick a hook and revise the script. Both production paths use your own Codex allowance.
4. Open **My videos** to track the job. Once the export is available, play it and choose **Download all five files**. Record your narration against `recording_script.md` and merge it with `video.mp4` in your editor. Captions are already visible in the MP4. You control publication.

## Verify the installation

Run these checks from `v2/` on a fresh installation before submitting a job. The last command checks that a single worker can initialize and exit with an empty queue. Stop any other worker for this installation first.

```bash
.venv/bin/python -m unittest discover -s tests
npm test
.venv/bin/python worker.py --once
```

The clean-checkout check at [`dfa445438c47`](https://github.com/goyaljai/one-minute-edge/commit/dfa445438c473bd7e7bde96c7c53e1c9d7c263e0) passed the Remotion build, 122 Python tests and 38 JavaScript tests. A full video using a second Codex account was outside that check. To verify your account, generate one video and confirm playback and download.

The separate [browser smoke test](v2/tests/browser.mjs) at that revision selects both images on the Logo page. In a temporary checkout, targeting the image named **Current logo** let the test complete at both 390 px and 1366 px.

---

<details>
<summary>Earlier Studio version · legacy setup and renderer documentation</summary>

## One-Minute Edge (legacy)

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

</details>
