#!/bin/sh
set -eu
: "${PREVIEW_BIND:?Use the private bridge}"
: "${PROXY_ADDRESS:?Use the reverse proxy address}"
base=$(pwd -P)
packages=$("$base/.venv/bin/python" -B -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
test -d "$base/.work/owner-web/data"
test -f "$base/.work/owner.env"
systemd-run --unit=edge-studio-v3-owner --description="Private Studio v3 owner workspace" \
    --property="EnvironmentFile=$base/.work/owner.env" \
    --property="BindReadOnlyPaths=$base/.work/owner-web:/opt $packages:/opt/deps" \
    --property="BindPaths=$base/runtime:/opt/data" --property=WorkingDirectory=/opt \
    --property=ProtectSystem=strict --property=ReadWritePaths=/opt/data \
    --property=InaccessiblePaths=-/var/lib/edge-studio --property=ProtectHome=tmpfs \
    --property=ProtectProc=invisible --property=NoNewPrivileges=yes --property=PrivateDevices=yes \
    --property=PrivateTmp=yes --property=RestrictSUIDSGID=yes --property=CapabilityBoundingSet= \
    --property=IPAddressDeny=any --property="IPAddressAllow=$PREVIEW_BIND $PROXY_ADDRESS" \
    --property=RestrictAddressFamilies="AF_INET AF_UNIX" --property=UMask=0077 \
    --property=Restart=on-failure --property=RestartSec=5 \
    --property=MemoryMax=512M --property=CPUQuota=35% --property=Nice=10 \
    --setenv=PYTHONDONTWRITEBYTECODE=1 --setenv=PYTHONPATH=/opt/deps \
    /usr/bin/python3 -B -m gunicorn --bind "$PREVIEW_BIND:8484" --workers 1 --threads 3 \
    --worker-tmp-dir /dev/shm --access-logfile /dev/null 'app:create_app()'
