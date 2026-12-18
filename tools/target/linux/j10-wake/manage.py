#!/usr/bin/env python3
"""Install, upgrade or roll back the Q6A J10 wake unit."""
import argparse
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
UNITS = Path("/etc/systemd/system")
NAME = "q6a-j10-touch-wake.service"
LEGACY = ("q6a-35h-touch-wake.service", "q6a-greeter-touch-wake.service")
HELPER = Path("/usr/local/libexec/q6a-j10-touch-wake.py")
LINK = UNITS / "graphical.target.wants" / NAME
PREVIOUS = Path("/var/lib/q6a-j10-touch-wake/previous")
MODULES = Path("/etc/modules-load.d/q6a-j10-touch-wake.conf")
TRIAL = "q6a-restore-greeter-wake.timer"
# Only migrate the known greeter-only pilot, with its exact systemd unit.
GREETER_HASHES = (
    "dc9c45fc2ebfe4dcd63fa98b911927756d5b636560a9c926f6dd3420c854db40",
    "08a566fe12e707690389f43581156b64a9329b9a0d88d9115bdfbed02dd86d96",
)


def systemctl(*args):
    return subprocess.check_output(("/usr/bin/systemctl", *args), text=True, timeout=45).strip()


def active(name):
    return systemctl("show", name, "-p", "ActiveState", "--value") == "active"


def payload():
    files = {
        HELPER: (HERE / "j10_wake.py").read_bytes(),
        UNITS / NAME: (HERE / NAME).read_bytes(),
        MODULES: b"uinput\n",
    }
    # The original enablement and existing drop-ins survive migration.
    for unit in LEGACY:
        files[UNITS / (unit + ".d") / "95-j10-wake.conf"] = (
            f"[Unit]\nConditionPathExists=!{LINK}\n".encode()
        )
    return files


def preflight():
    model = Path("/sys/firmware/devicetree/base/model").read_bytes().rstrip(b"\0")
    if model != b"Radxa Dragon Q6A" or os.uname().machine != "aarch64":
        raise RuntimeError("Only Radxa Dragon Q6A arm64 is supported")
    if not Path("/dev/uinput").is_char_device():
        raise RuntimeError("Load the uinput module first")
    if active(TRIAL):
        raise RuntimeError("Wait for the temporary wake experiment to finish")
    subprocess.run(["/usr/bin/python3", "-I", "-B", HERE / "j10_wake.py", "--check"],
                   check=True, timeout=20)
    subprocess.run(["/usr/bin/systemd-analyze", "verify", HERE / NAME], check=True, timeout=30)


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("xb")
    try:
        with stream:
            stream.write(data)
            os.fchmod(stream.fileno(), 0o644)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def restore(previous, created):
    if LINK.is_symlink():
        systemctl("disable", NAME)
    if systemctl("show", NAME, "-p", "LoadState", "--value") == "loaded":
        systemctl("stop", NAME)
    for path in reversed(created):
        path.unlink(missing_ok=True)
    systemctl("daemon-reload")
    for unit in previous:
        systemctl("start", unit)
    PREVIOUS.unlink(missing_ok=True)
    print("Removed J10 wake. Previous services requested:", *previous)


def install():
    preflight()
    files = payload()
    for path in [*files, PREVIOUS, LINK]:
        if path.is_symlink() or path.exists():
            raise RuntimeError(f"Refusing to overwrite {path}")
    if systemctl("show", NAME, "-p", "LoadState", "--value") != "not-found":
        raise RuntimeError("A J10 wake unit already exists")
    previous = [unit for unit in LEGACY if active(unit)]
    if len(previous) > 1:
        raise RuntimeError("Multiple legacy wake services running")
    write_new(PREVIOUS, "\n".join(previous).encode())
    created = []
    try:
        for path, data in files.items():
            write_new(path, data)
            created.append(path)
        systemctl("daemon-reload")
        for unit in previous:
            systemctl("stop", unit)
        systemctl("enable", NAME)
        systemctl("start", NAME)
        if (not active(NAME) or not LINK.is_symlink() or
                any(active(unit) for unit in LEGACY)):
            raise RuntimeError("Expected J10 wake as the only active helper")
        print(systemctl("show", NAME, "-p", "ActiveState", "-p", "StatusText", "-p", "UnitFileState"))
    except BaseException:
        restore(previous, created)
        raise


def replace_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            os.fchmod(stream.fileno(), 0o644)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def checked_read(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Expected a regular file: {path}")
    return path.read_bytes()


def update(revert=False):
    if not revert:
        preflight()
    if not LINK.is_symlink() or LINK.resolve() != UNITS / NAME:
        raise RuntimeError("J10 wake is not enabled as expected")
    if any(u not in LEGACY for u in checked_read(PREVIOUS).decode().splitlines()):
        raise RuntimeError("Unexpected saved unit name")
    if any(active(u) for u in LEGACY) or (not revert and not active(NAME)):
        raise RuntimeError("Unexpected wake service state")
    files = payload()
    paths = (HELPER, UNITS / NAME)
    current = {p: checked_read(p) for p in files}
    for path in files:
        if (revert or path not in paths) and current[path] != files[path]:
            raise RuntimeError(f"Refusing to overwrite changed file: {path}")
    backup = PREVIOUS.parent / "greeter-only"
    if backup.is_symlink() or PREVIOUS.parent.is_symlink():
        raise RuntimeError("Invalid J10 backup directory")
    old = {p: checked_read(backup / p.name) if revert else current[p] for p in paths}
    if tuple(hashlib.sha256(old[p]).hexdigest() for p in paths) != GREETER_HASHES:
        raise RuntimeError("Unknown greeter-only version. No changes made.")
    if not revert:
        backup.mkdir(mode=0o700, exist_ok=True)
        for path in paths:
            saved = backup / path.name
            if not saved.exists():
                write_new(saved, old[path])
            if checked_read(saved) != old[path]:
                raise RuntimeError(f"Invalid previous backup: {saved}")

    def apply(version):
        for path in paths:
            replace_file(path, version[path])
        systemctl("daemon-reload")
        systemctl("restart", NAME)
        if not active(NAME) or any(active(u) for u in LEGACY):
            raise RuntimeError("Expected J10 wake as the only active helper")

    try:
        apply(old if revert else files)
    except BaseException:
        apply(current)
        raise
    print("Restored greeter-only wake." if revert else "Enabled J10 wake at GDM and on the desktop.")
    print(systemctl("show", NAME, "-p", "ActiveState", "-p", "StatusText", "-p", "UnitFileState"))


def rollback():
    files = payload()
    previous = PREVIOUS.read_text().splitlines()
    if any(unit not in LEGACY for unit in previous):
        raise RuntimeError("Unexpected saved unit name")
    for path, data in files.items():
        if path.is_symlink() or (path.exists() and path.read_bytes() != data):
            raise RuntimeError(f"Refusing to remove changed file: {path}")
    if (LINK.is_symlink() and LINK.resolve() != UNITS / NAME) or (LINK.exists() and not LINK.is_symlink()):
        raise RuntimeError(f"Unexpected enablement link: {LINK}")
    restore(previous, [p for p in files if p.exists()])


def interrupted(signum, frame):
    raise InterruptedError(f"Signal {signum}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "install", "update", "revert", "rollback"))
    args = parser.parse_args()
    if args.action == "check":
        preflight()
        return
    if os.geteuid() != 0:
        raise PermissionError("Use sudo to change the installed wake service")
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, interrupted)
    if args.action == "install":
        install()
    elif args.action in ("update", "revert"):
        update(revert=args.action == "revert")
    else:
        rollback()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
