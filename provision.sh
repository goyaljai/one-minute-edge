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
mkdir -p models/onnx models/voices models/stt sample rig static
base=https://huggingface.co/met4citizen/Kokoro-82M-v1.0-ONNX-HeadTTS/resolve/e59760823f255b42c54038c6f274c32bfe9b0fa0
for file in README.md config.json tokenizer.json tokenizer_config.json voices/am_eric.bin onnx/model_quantized.onnx; do
    curl -fLsS --retry 3 "$base/$file?download=true" -o "models/$file"
done
for file in config.json tokenizer.json vocabulary.txt model.bin; do
    curl -fLsS --retry 3 "https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/$file?download=true" -o "models/stt/$file"
done
curl -fsSL https://huggingface.co/hexgrad/Kokoro-82M/raw/main/VOICES.md -o models/VOICES.md
curl -fsSL https://huggingface.co/hexgrad/Kokoro-82M/raw/main/README.md -o models/KOKORO.md
echo '[{"text":"Could your phone run its own A I? Start by looking at the weights."}]' > sample/lines.json
node voice.mjs sample
ffmpeg -y -v error -i sample/beat0.wav static/voice.mp3
.venv/bin/python -c "import wave,json; f=wave.open('sample/beat0.wav'); assert f.getnframes()>0; assert all(json.load(open('sample/beat0.json'))[k] for k in ('words','visemes','phonemes'))"
blender=${BLENDER:-/opt/blender-4.3.2-linux-x64/blender}
"$blender" -b -t 3 -P bit.py -- static hero
"$blender" -b -t 3 -P bit.py -- rig poses
"$blender" -b -t 3 -P bit.py -- rig action
"$blender" -b -t 3 -P props.py -- rig props
.venv/bin/python -c "from PIL import Image; Image.open('static/workshop.png').save('static/workshop.webp',quality=94)"
test -s rig/anchors.json
test -s rig/chat.png
test -s static/workshop.webp
