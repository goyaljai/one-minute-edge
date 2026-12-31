# Production readiness · 31 December 2026

This is the release checklist for the production Studio at `/v2/`. Ship only the
`studio-v2-phase1` branch. Keep the default branch and unrelated projects intact.

## Release criteria

- [x] Confirm the scope with the owner. Preserve previous exports, renew all 17
  requests, use the current Studio logo and "LevelUp with Jai" on new work,
  preserve the configured store link and require an owner publication decision.
- [x] Retain the four original comparison files, stills, scripts, measurements
  and review notes outside the disposable workspace. Record unresolved findings.
- [x] Integrate the reusable parts of the verified pipeline. Production must
  accept arbitrary briefs, choose components by capability, and work without
  example prompts, hardcoded subjects, job IDs or one-off direction files.
- [x] Rehearse the automatic path from submission through review and download.
  Verify bounded repairs, changed evidence, independent technical blocks,
  no automatic publication, language selection and a fresh brand snapshot.
- [x] Run the Python and JS tests, build Remotion, inspect the diff and public
  history, and confirm there are no owner inputs, tokens or generated media.
- [x] Commit and fast-forward the production branch. Verify the remote commit.
- [x] Stage and smoke-test the site and worker. Drain safely, keep a rollback
  point, install, then check private access, real playback and downloads.
- [x] Archive the old series manifest and replace the queue once, preserving
  prior videos. Verify the job count, ordering, settings and running worker.
- [x] Remove the disposable pilot workspace and only clean, merged testing
  worktrees. Preserve the production checkout and private review files.

## Operating rules

- Generate silent portrait video automatically. Technical checks run before the
  owner can approve publication. Scores inform that decision. A held video
  remains playable and downloadable. Approval never posts to a third party.
- Keep one active job. Count every attempted repair. Never re-review unchanged
  evidence, replace a better candidate on a tie, or loop through new editions.
- Treat prior assets as immutable snapshots. A new submission resolves the
  current brand. Never alter an already delivered MP4 in place.
- If a release check fails, stop the transition and restore the last known
  working checkout, service snapshots and pending queue before resuming.

## Review evidence

Both retained comparisons passed the technical gates, including 3,410 decoded
frames across both new files. Both blind orders favored each new render. The
independent reviewer still identified an ending mismatch in the visual notes,
and a distinction between a single command and multiple measured responses.
Keep those findings in the private report. The production end-card requirements
now describe the component that actually appears. The independent critic remains
advisory. It missed local motion on its own in three calibration trials. Keep
the independent motion and repeated-action checks mandatory.

Release tests passed for 122 Python cases and 38 JavaScript cases. A direct
render of both localized closing cards exposed an overflow with a shorter
brand name. The renderer now measures loaded glyphs before layout. Both
closing cards passed the repeat test and a 360-pixel visual inspection.

## Rollout evidence

The mobile and desktop browser checks passed at viewport widths 390 and 1366.
The authenticated tests verified the configured app name and store link,
the logo on a new submission, the brand ZIP, unique queue entries, the
active job, playback and seeking, and all five download hashes. Anonymous
requests could not fetch the media. The previous exports are under Archive.

The first restarted request exposed a text-based error dispatch left over
from an older agent response. The script recovered in place. Roles are now
typed for live validation errors and old checkpoints still parse. A regression
test exercises the real validation and retry boundary with a simulated CLI.

Release complete means the service runs the new code and accepted the queue.
Each individual video still needs its own final checks and owner decision.
