# Voice production

The normal English and Hinglish request paths remain available. Enable the optional `voice_production=master` form field for Rohit or IndicF5. This selects a prepared speech track and a separate mastered copy. In the voice selector both Hinglish choices play the same opening sample when this option is enabled. Indic-Speak is an optional service adapter and is only available when configured explicitly. No failed call changes the provider.

## Processing

- `registry.json` records model versions, speaker information, reference support and style controls. The active local adapters are `indic.py` and `parler.py`. Keep their separately provisioned environments and model caches.
- `technical.json` holds global pronunciations. The optional project dictionary takes precedence. The form accepts one `term = Hindi spelling` per line. Preserve the original display line and use the approved phonetic line as the authority for code mixing. The Reel renderer suppresses word highlights when recognition only supplies estimated boundaries.
- A section is one beat. The provider caches the audio by voice model, speech, and relevant delivery settings. The recognition cache also checks the audio content and both transcripts. The existing pronunciation review can request individual pickups. The original WAV files are retained.
- The mix uses timed taps and an optional licensed `rig/score.wav` with speech ducking. `production.py` keeps the dry mix and masters a copy with a high-pass filter, gentle EQ and compression, optional de-essing and loudness normalization. It checks the duration, peak, quiet intervals, abrupt boundaries and levels. No pitch shift or tempo adjustment is applied by mastering.
- The resulting `voice-production.json` has each section's original and spoken text, waveform, audio hash, scene interval, processing profile and checks. The studio presents each recording alongside its waveform. Audio review still requires speech evidence.

## Same-script audition

The sample in `sample.json` contains nine lines. Render the same lines into separate `indic` and `rohit` folders, using the provider adapters and local model caches. With both complete, run `.venv/bin/python -m narration.compare STUDY_DIRECTORY OUTPUT_DIRECTORY`. This generates a raw and mastered WAV for each narrator and a JSON report. The harness never truncates speech or speeds up a take to meet a duration. If a take exceeds one minute compare the uncut recording and report its measured duration.

Use one active video job per worker. Run long auditions separately from video jobs. Keep the raw section files when retrying interrupted work so only missing sections need synthesis.
