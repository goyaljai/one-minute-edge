"""Generate persistent units for an existing private deployment. Never start a service."""
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import os
import re
import subprocess
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".work/boot"
PRIVATE = [IPv4Network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def safe_path(path):
    path = Path(path)
    if not re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(path)) or path.resolve(strict=True) != path:
        raise ValueError("Use canonical absolute paths without symlinks or shell escapes")
    return path


def web(owner, bridge, proxy, packages):
    name = "owner" if owner else "preview"
    if owner:
        private = f"BindPaths={ROOT}/runtime:/opt/data\nReadWritePaths=/opt/data\n"
    else:
        private = "DynamicUser=yes\nUser=edge-v3-preview\n"
    return f"""[Unit]
Description=Private Studio v3 {name}
After=network-online.target docker.service
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
{private}EnvironmentFile={ROOT}/.work/{name}.env
BindReadOnlyPaths={ROOT}/.work/{name}-web:/opt {packages}:/opt/deps
WorkingDirectory=/opt
ProtectSystem=strict
InaccessiblePaths=-/var/lib/edge-studio -/var/lib/edge-studio-v2 -/root/Jai-v2
ProtectHome=tmpfs
ProtectProc=invisible
NoNewPrivileges=yes
PrivateDevices=yes
PrivateTmp=yes
RestrictSUIDSGID=yes
CapabilityBoundingSet=
IPAddressDeny=any
IPAddressAllow={bridge} {proxy}
RestrictAddressFamilies=AF_INET AF_UNIX
UMask=0077
Restart=on-failure
RestartSec=5
MemoryMax={512 if owner else 256}M
CPUQuota={35 if owner else 25}%
Nice=10
Environment=PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/deps
ExecStart=/usr/bin/python3 -B -m gunicorn --bind {bridge}:{8484 if owner else 8483} --workers 1 --threads {3 if owner else 2} --worker-tmp-dir /dev/shm --access-logfile /dev/null app:create_app()

[Install]
WantedBy=multi-user.target
"""


def worker(auth, cli_dir, legacy_source=None):
    excluded = f" -{legacy_source}" if legacy_source else ""
    return f"""[Unit]
Description=Studio v3 export worker
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory={ROOT}
EnvironmentFile={ROOT}/.env
Environment=TMPDIR={ROOT}/.work/tmp PYTHONDONTWRITEBYTECODE=1
Environment=CODEX_HOME={ROOT}/.work/codex HOME={ROOT}/.work/tmp
Environment=XDG_CACHE_HOME={ROOT}/.work/tmp XDG_CONFIG_HOME={ROOT}/.work/tmp
Environment=PATH={cli_dir}:/usr/local/bin:/usr/bin:/bin
Environment=STUDIO_V3_RELOAD=1 PYTHONPATH={ROOT}
Restart=on-failure
RestartSec=10
UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
PrivateDevices=yes
Nice=18
CPUWeight=10
IOWeight=10
CPUQuota=100%
MemoryMax=3G
TasksMax=256
ProtectSystem=strict
ProtectHome=tmpfs
ProtectProc=invisible
PrivateTmp=yes
BindReadOnlyPaths={ROOT}
BindPaths={ROOT}/runtime {ROOT}/.work/tmp {ROOT}/.work/codex
InaccessiblePaths=-/opt/edge-studio -/var/lib/edge-studio -/var/lib/edge-studio-v2 -/root/Jai-v2{excluded}
InaccessiblePaths={ROOT}/.work/owner.env {ROOT}/.work/preview.env
BindReadOnlyPaths={auth}:{ROOT}/.work/codex/auth.json
ExecStart={ROOT}/.venv/bin/python -B -u worker.py

[Install]
WantedBy=multi-user.target
"""


def main():
    safe_path(ROOT)
    packages = safe_path(sysconfig.get_paths()["purelib"])
    if not packages.is_relative_to(ROOT / ".venv"):
        raise ValueError("Run with the V3 virtual environment")
    auth = safe_path(os.environ["STUDIO_CLI_AUTH_FILE"])
    cli_dir = safe_path(os.environ["STUDIO_CLI_DIR"])
    if (auth!=Path("/root/.codex/auth.json") or not auth.is_file()
            or auth.stat().st_mode & 0o077 or not auth.stat().st_size or auth.stat().st_nlink!=1
            or not cli_dir.is_relative_to(ROOT/".work")
            or not (cli_dir/"codex").resolve().is_relative_to(ROOT/".work")
            or not os.access(cli_dir / "codex", os.X_OK)):
        raise ValueError("Use the existing operator login and a private V3 CLI installation")
    legacy_source = None
    if os.environ.get("STUDIO_LEGACY_SOURCE"):
        legacy_source = safe_path(os.environ["STUDIO_LEGACY_SOURCE"])
        if legacy_source.is_relative_to(ROOT) or ROOT.is_relative_to(legacy_source):
            raise ValueError("The excluded legacy source path overlaps the V3 tree")
    bridge, proxy = (IPv4Address(os.environ[key]) for key in ("PREVIEW_BIND", "PROXY_ADDRESS"))
    if bridge == proxy or not all(any(ip in net for net in PRIVATE) for ip in (bridge, proxy)):
        raise ValueError("Use distinct private bridge and proxy addresses")
    for path in (".env", ".work/owner.env", ".work/preview.env"):
        if safe_path(ROOT / path).stat().st_mode & 0o077:
            raise ValueError("Check private environment file permissions")
    for path in ("runtime/jobs", ".work/owner-web/data", ".work/preview-web/preview/jobs",
                 ".work/codex", ".work/tmp"):
        safe_path(ROOT / path)
    target = safe_path(ROOT / ".work/codex/auth.json")
    if not target.is_file() or target.stat().st_size or target.stat().st_nlink!=1:
        raise ValueError("Use a fresh empty file as the worker credential mount point")
    units = {"edge-worker-v3-live.service": worker(auth, cli_dir, legacy_source)}
    for name in ("preview", "owner"):
        units[f"edge-studio-v3-{name}.service"] = web(name == "owner", bridge, proxy, packages)
    os.umask(0o077)
    OUTPUT.mkdir(exist_ok=True)
    safe_path(OUTPUT)
    for name, text in units.items():
        path = OUTPUT / name
        if path.is_symlink():
            raise ValueError("Unexpected unit symlink")
        path.write_text(text)
    subprocess.run(["systemd-analyze", "verify", "--generators=no", "--recursive-errors=no",
                    "--man=no", *(str(OUTPUT / name) for name in units)], check=True,
                   env={**os.environ, "SYSTEMD_UNIT_PATH": f"{OUTPUT}:"})
    print("Verified all three V3 units under .work/boot. No service changed.")


if __name__ == "__main__":
    main()
