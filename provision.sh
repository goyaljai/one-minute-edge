#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm ci
.venv/bin/python -m visual.registry
node subtitles/build.mjs
node subtitles/build.mjs visual-bundle
PLAYWRIGHT_BROWSERS_PATH=0 node_modules/.bin/playwright install --only-shell chromium
ln -sfn "$(find node_modules/playwright-core/.local-browsers -name chrome-headless-shell -type f -printf '%h\n' | head -1)" chromium
mkdir -p models/runtime rig static
blender=${BLENDER:-/opt/blender-4.3.2-linux-x64/blender}
"$blender" -b -t 3 -P bit.py -- static hero
"$blender" -b -t 3 -P bit.py -- rig poses
"$blender" -b -t 3 -P bit.py -- rig action
"$blender" -b -t 3 -P props.py -- rig props
.venv/bin/python -c "from PIL import Image; Image.open('static/workshop.png').save('static/workshop.webp',quality=94)"
test -s rig/anchors.json
test -s rig/chat.png
test -s static/workshop.webp
