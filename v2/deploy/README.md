# Studio V2 operations

The production entry is `/v2/`. The device login and all existing owner job URLs remain under `/v2/owner/`. A plain visit opens the owner workspace. Older signed pilot links use a client-side fragment. The entry page sends those links to the isolated review login at `/v2/review/`. Existing `/v2/motion/` and `/v2/jobs/…` links still use the read-only snapshot. The retired `/studio` paths return 404.

Use a trusted terminal in the existing V2 directory. Keep the whole installation private, including `.env`, `.work/`, `runtime/`, the owner and review signing environments, device invitations and the CLI login. Never print secrets, save access links in Git or expose the worktree as a static document root. A repository checkout alone cannot open the production workspace.

## Normal boot and recovery

| Unit | Responsibility |
| --- | --- |
| `edge-studio-v2-owner.service` | Owner app on the private bridge, port 8474. Read-only web snapshot with a writable V2 data mount. |
| `edge-studio-v2-preview.service` | Separate dynamic user on port 8473. Only the read-only pilot and motion study are mounted. |
| `edge-worker-v2-live.service` | Single low-priority export worker with a read-only CLI login mount and the V2 queue lock. |

The same three names are installed in `/etc/systemd/system/` and linked in `multi-user.target.wants/`. Existing transient units take precedence for the current boot. A running service may still report `transient` until released or rebooted. This preserves active exports and avoids a second consumer. All three services restart on failure. The web services wait for the network and Docker at boot.

Check the units and lock first. A worker holding `runtime/worker.lock` should be the main PID of `edge-worker-v2-live.service`. Never remove the lock or launch another worker by hand.

```sh
systemctl show edge-studio-v2-owner edge-studio-v2-preview edge-worker-v2-live \
  -p Id -p ActiveState -p FragmentPath -p MainPID
lslocks --notruncate --output PID,COMMAND,MODE,PATH | grep -F "$PWD/runtime/worker.lock"
```

If recovery is needed, verify the private files and mounts below and use the installed service names. Starting an already active unit leaves it running. Start the worker only when no other process owns the queue.

```sh
systemctl start edge-studio-v2-owner.service edge-studio-v2-preview.service
systemctl start edge-worker-v2-live.service
```

For an owner web update, review the source and confirm the existing owner environment is intact. Stage the snapshot and reload only the Gunicorn main process. Preserve the signing keys, cookie name, prefix and runtime directory. The review snapshot has its own environment and release process.

```sh
test -s .work/owner.env && .venv/bin/python -B deploy/owner.py &&
  systemctl kill --kill-whom=main --signal=HUP edge-studio-v2-owner.service
```

A device invitation is valid for one use within 24 hours. An owner session lasts 30 days. Use **Connect another device** in the authenticated workspace. If no paired device remains, issue a private invitation from the trusted terminal using `pairing.ticket(Settings.load())` with the worker settings. Keep the fragment out of requests, logs and source control. The owner usage meter reads only a sanitized weekly snapshot and shows a dash on stale data.

## Rebuild missing boot definitions

A restore requires the existing private installation or its trusted backup. Restore the V2 runtime, web snapshots, `.env`, `.work/owner.env`, `.work/preview.env`, CLI login mount source and V2 dependencies to their original paths. Preserve file permissions and the empty mount point at `.work/codex/auth.json`. Never copy CLI credentials into a web snapshot.

`deploy/boot.py` generates units under `.work/boot/` and checks them with systemd. It does not install or start services. For regeneration supply operator-local environment variables. Use `PREVIEW_BIND` for the private Docker bridge address, `PROXY_ADDRESS` for the Caddy container's address on that bridge, `STUDIO_CLI_DIR` for the directory containing the working CLI, `STUDIO_CLI_AUTH_FILE` for its existing authentication **file path** and `STUDIO_LEGACY_SOURCE` for the checkout excluded from the worker. Use canonical absolute paths. The bridge and proxy addresses must be distinct. Recheck both if a Docker network or container is recreated.

```sh
.venv/bin/python -B deploy/boot.py
```

Inspect the generated units privately. The following restores missing definitions and links without overwriting an unexpected unit or starting any process. It also works when the current boot has transient units of the same names.

```sh
(
  set -eu
  units=/etc/systemd/system
  for name in edge-studio-v2-owner edge-studio-v2-preview edge-worker-v2-live
  do
    file="$units/$name.service"
    link="$units/multi-user.target.wants/$name.service"
    if test ! -e "$file" && test ! -L "$file"
    then
      install -o root -g root -m 0644 ".work/boot/$name.service" "$file"
    fi
    cmp ".work/boot/$name.service" "$file"
    if test ! -e "$link" && test ! -L "$link"
    then
      ln -s "$file" "$link"
    fi
    test "$(readlink -f "$link")" = "$file"
  done
  systemctl daemon-reload
)
```

The two standalone example units and the original transient launcher scripts are for separate installations. Do not install or run them on the production host.

## Persistent proxy

Use the operator-supplied `PREVIEW_SITE` hostname and `PREVIEW_PROXY` container name. The active Caddyfile on the host is mounted as a single read-only file in the proxy. For a restore, preserve the other sites and the existing fallback. Install the contents of [Caddyfile.fragment](Caddyfile.fragment) inside only the chosen HTTPS site, before its fallback. Substitute the actual private bridge address for the literal `{$PREVIEW_BIND}` before installation. Keep the prefix intact. The legacy `deploy/route.py` helper refuses to change production routes.

Compare the adapted candidate against the live configuration first. Stop on changes outside Studio. Preserve the inode of a single-file bind mount and retain a private rollback copy until validation succeeds. Verify the container sees the expected file. Validate and gracefully reload only when the mounted configuration needs applying.

```sh
docker exec "$PREVIEW_PROXY" caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile &&
  docker exec "$PREVIEW_PROXY" caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
```

Check mounted and running configurations for equality without printing either.

```sh
.venv/bin/python -B - <<'PY'
import json
from deploy.route import active, call
mounted = json.loads(call(["caddy", "adapt", "--adapter", "caddyfile",
                            "--config", "/etc/caddy/Caddyfile", "--validate"]))
if active() != mounted:
    raise SystemExit("The proxy configuration differs from the persistent file")
print("Persistent and running proxy configurations match")
PY
```

## Verify access and playback

Use a playable owner job ID from the private collection. These checks pair fresh browser sessions, verify cookie separation, navigation, playback, byte ranges and downloads, then sign out. They do not submit video jobs. The pilot check uses the existing snapshot and generates a signed link in memory.

```sh
curl --fail --silent --show-error "https://$PREVIEW_SITE/v2/owner/health"
curl --fail --silent --show-error "https://$PREVIEW_SITE/v2/health"
node deploy/check-owner.mjs "$PLAYABLE_JOB_ID"
node deploy/smoke.mjs --film --motion
```

For a web regression, restore the last reviewed V2 snapshot and reload only its web process. For a proxy regression, restore only the affected V2 directives, validate and reload. The retired V1 outputs and model caches have been deleted. Reverting the proxy cannot recover them.

## Visual review and corrected editions

Automatic jobs now review rendered scene sequences before encoding. A separate critic examines the actual previews. The director may repair rejected scenes twice. Replacements of existing artwork need independent art approval. Code validates the revised plan and checks the rendered layout again. A failed repair restores the last valid preview. The final MP4 receives its own frame checks and review.

Unresolved findings remain visible in a downloadable draft. A missing app logo is recorded separately. Neither a technically valid MP4 nor a passing unit test is a visual acceptance.

After authorization, queue a single correction of each current verified draft with the existing private environment loaded.

```sh
.venv/bin/python -B worker.py --queue-all-drafts
```

The command is idempotent. It excludes archived development pilots. Original videos remain at their original paths. Corrected editions use the same job IDs under the private data root's corrections/jobs directory. They wait for the ordinary queue to drain and share the single worker. The owner page exposes both versions. A second correction cannot be queued by this command.

To resume a specific interrupted corrected edition after fixing its cause, use the existing recovery commands with --corrected. They retain their checkpoint restrictions. Never delete a completed original or fabricate an approval to bypass a failed check.

After testing and deploying a fix, an operator can resume a failed automatic job with `.venv/bin/python -B worker.py --retry-failed JOB_ID`. This reuses its saved script and artwork and preserves any script approval. It records the old failure and permits one operator retry per source revision. Existing automatic recovery limits remain in force. If deterministic checks reject the saved scene plan, the command archives that plan and its preview approvals and returns it to the director. Completed videos and partial encodes cannot use this command. A valid plan with approved render previews must use its existing export recovery path.

Before acquiring artwork for an unfinished plan, the worker compares each resource request with its pinned asset. Matching assets are reused. A changed request archives the previous pin and its review history under the job's asset-history directory. The replacement then uses the ordinary library search, generation and independent approval process. An approved render or existing encode locks its pins. This reconciliation never overwrites the shared library or rewrites completed videos.

Timing repair constrains the editor's returned lines to the calculated word budget and validates the resulting frame schedule. Copy editors receive the owner's brief. On the final bounded editorial attempt, the final editor can repair an unanswered hook, but the revised script must pass a fresh independent topic comparison before approval. The next-lesson connection must not replace the current takeaway. Scripts that still fail these checks remain visibly blocked.
