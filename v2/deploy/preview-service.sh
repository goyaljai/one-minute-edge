#!/bin/sh
# Run from the V3 application directory. Only the web snapshot and dependencies are visible under /opt.
set -eu
: "${PREVIEW_BIND:?Set the private proxy bridge address}"
: "${PROXY_ADDRESS:?Set the proxy client IP}"
base=$(pwd -P)
packages=$("$base/.venv/bin/python" -B -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
test -f "$base/.work/preview.env"
test -d "$base/.work/preview-web/deps"
systemd-run --unit=edge-studio-v3-preview --description="Private Studio v3 preview" \
    --property=DynamicUser=yes --property=User=edge-v3-preview \
    --property="EnvironmentFile=$base/.work/preview.env" \
    --property="BindReadOnlyPaths=$base/.work/preview-web:/opt $packages:/opt/deps" \
    --property=WorkingDirectory=/opt --property=ProtectSystem=strict \
    --property=InaccessiblePaths=-/var/lib/edge-studio \
    --property=ProtectHome=tmpfs --property=ProtectProc=invisible \
    --property=NoNewPrivileges=yes --property=PrivateDevices=yes \
    --property=PrivateTmp=yes --property=RestrictSUIDSGID=yes --property=CapabilityBoundingSet= \
    --property=IPAddressDeny=any --property="IPAddressAllow=$PREVIEW_BIND $PROXY_ADDRESS" \
    --property=Restart=on-failure --property=RestartSec=5 \
    --property=MemoryMax=256M --property=CPUQuota=25% --property=Nice=10 \
    --setenv=PYTHONDONTWRITEBYTECODE=1 --setenv=PYTHONPATH=/opt/deps \
    /usr/bin/python3 -B -m gunicorn --bind "$PREVIEW_BIND:8483" --workers 1 --threads 2 \
    --worker-tmp-dir /dev/shm --access-logfile /dev/null 'app:create_app()'
