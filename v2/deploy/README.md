# Private pilot handoff

The approved preview runs as a transient web-only service. It receives a read-only snapshot of the one selected job and its two reviewed illustrations. There is no queue or worker in this service. The signer is private and separate from both v1 and the authoring worktree. The private link grants seven days to open the preview. Never publish the link or commit the private environment. Access is cleared on sign-out. The service survives the shell closing, but it must be started again after a host reboot. The live proxy route must be restored after a shared proxy configuration reload.

From v2, set `PREVIEW_SITE`, `PREVIEW_BIND`, `PROXY_ADDRESS` and `PREVIEW_PROXY` in the operator's environment to the existing site hostname, private bridge address, proxy IP and Caddy container name. Keep these values out of Git. With authorization, run the following commands.

```sh
.venv/bin/python -B deploy/preview.py "$JOB_ID"
sh deploy/preview-service.sh
.venv/bin/python -B deploy/route.py check
.venv/bin/python -B deploy/route.py enable
node deploy/smoke.mjs --film
```

The route helper validates the exact live Caddy configuration and changes only its tagged preview routes. To withdraw preview access, run `.venv/bin/python -B deploy/route.py remove` followed by `systemctl stop edge-studio-v2-preview.service`. Confirm that the old app still responds. Only the reviewed video snapshot is exposed. Prepare a different signing environment for a new handoff.

## Private owner workspace

The owner preview at `/v2/owner/` is independent of the read-only review at `/v2/`. The two prefixes have different cookies, secrets, data mounts and units. Both survive closing the terminal. The running handoff uses transient units and proxy routes. They must be restored after a reboot or proxy rebuild. Keep the handoff folder, owner environment, data and job snapshots private.

For the existing private bridge, use the same operator-supplied variables as above. With the v2 settings available, stage the isolated web snapshot and verify reachability before adding its route.

```sh
.venv/bin/python -B deploy/owner.py
sh deploy/owner-service.sh
.venv/bin/python -B deploy/route.py owner-check
.venv/bin/python -B deploy/route.py owner-enable
node deploy/check-owner.mjs "$PLAYABLE_JOB_ID"
```

For a web-only update, stage again and send HUP solely to the main process of `edge-studio-v2-owner`. Do not interrupt the worker. To withdraw owner access, use `deploy/route.py owner-remove` via the v2 interpreter and stop just the owner web unit. Stopping the worker in the middle of a render interrupts encoding. Wait for a job boundary where possible. Use a single worker, independent credentials and no access to the earlier app data. Weekly usage is read via the CLI account limits RPC in the worker. Only the percentage, reset and check times go to the owner web process. If stale, the meter displays no estimate.

Use Connect another device to issue a one-use link for up to 24 hours. The login cookie lasts 30 days. The fragment never goes into HTTP access logs. For a lost device session, generate a replacement pairing in a trusted terminal using `pairing.ticket(Settings.load())`, with the worker settings. Never commit or share these links.

## Full authoring deployment after separate authorization

These examples have not been activated. The current worker runs an independent script check, layout previews, a single silent render and review. Owner approval is only needed when the owner explicitly requests editing. Put only the reviewed v2 tree in `/opt/edge-studio-v2`. Prepare a dedicated unprivileged `studio-v2` user. The host needs a compatible Node 20+, Python 3.12 with venv support, FFmpeg, Chromium libraries and a Codex executable available to that user. Keep its isolated CLI login under `/var/lib/edge-studio-v2/agent`. Never link production storage or copy production environment files.

## Prepare

Run the following as an operator with a reviewed, clean release tree. Build the bundle in this independent directory with low CPU priority. The web and worker units both read a private environment file. Populate it from `.env.example`, with two different long random values and the owner-confirmed listing. Do not commit it. If production uses a custom data directory, set `STUDIO_DATA` in the service environment to its absolute path so the startup guard can compare it. Keep the port and v2 data root aligned with both unit files and proxy.

```sh
cd /opt/edge-studio-v2
install -d -o studio-v2 -g studio-v2 -m 0700 /var/lib/edge-studio-v2{,/tmp,/agent}
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
npm ci
PLAYWRIGHT_BROWSERS_PATH="$PWD/.chromium" ./node_modules/.bin/playwright install chromium --only-shell
nice -n 15 npm run build
TMPDIR="$PWD/.work" .venv/bin/python -B -m unittest discover -s tests
npm test
```

## Start and check

Once the service account can authenticate with the CLI and the environment is ready, review both unit files and start only the new services.

```sh
install -m 0644 deploy/edge-*-v2.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now edge-studio-v2.service edge-worker-v2.service
curl --fail http://127.0.0.1:8473/v2/health
```

For Caddy, save a backup of the active site. Insert the fragment within the appropriate HTTPS site before a catch-all. Preserve the existing paths. After approval, use `caddy validate --config /etc/caddy/Caddyfile` and `caddy reload --config /etc/caddy/Caddyfile`. Check the HTTPS login page, confirm `/v2/library` needs authentication and verify the existing Studio remains reachable. Do not use `handle_path`, which strips the prefix.

## Roll back

Remove only the new route fragment, validate and reload the proxy with the same commands. Then run `systemctl disable --now edge-worker-v2.service edge-studio-v2.service`. Preserve the v2 data root and secrets for inspection. No v1 database migration, service restart or file replacement is involved.
