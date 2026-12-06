#!/usr/bin/env python3
"""Restore the validated IMX296 and dual AR0234 boot selection on the Dragon Q6A."""

import argparse
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ESP = Path("/boot/efi")
COMPATIBLE = Path("/proc/device-tree/compatible")
CAMERA_OVERLAYS = {"ar0234-cam2.dtbo", "ar0234-cam3-100khz.dtbo", "q6a-cam1-innomaker-imx296.dtbo"}
RETIRED = ("imx519-cam3.dtbo", "imx519-cam3-clock-test-100k.dtbo")


def need(condition, message):
    if not condition:
        raise SystemExit(message)


def fdt(tree, node, key, kind="s"):
    return subprocess.check_output(["fdtget", "-t", kind, tree, node, key], text=True).strip()


def fields(entry, key):
    return [word for line in entry.splitlines() if line.split()[:1] == [key] for word in line.split()[1:]]


def edit_overlays(text, rewrite):
    return "".join(re.sub(r"\S+", lambda match: rewrite(match.group()), line)
                   if line.split()[:1] == ["devicetree-overlay"] else line
                   for line in text.splitlines(keepends=True))


def validate(tree):
    need("radxa,dragon-q6a" in fdt(tree, "/", "compatible").split(), "Wrong base device tree")
    camss = fdt(tree, "/__symbols__", "camss")
    for symbol, phy, sensor, compatible in (
            ("cci0_i2c0", 0, "camera@1a", "sony,imx296"),
            ("cci1_i2c0", 2, "ar0234@10", "onnn,ar0234cs"),
            ("cci1_i2c1", 3, "ar0234@10", "onnn,ar0234cs")):
        bus = fdt(tree, "/__symbols__", symbol)
        device = f"{bus}/{sensor}"
        sender = f"{device}/port/endpoint"
        receiver = f"{camss}/ports/port@{phy}/endpoint"
        need(compatible in fdt(tree, device, "compatible").split(), f"Unexpected sensor on CSIPHY{phy}")
        need(fdt(tree, sender, "remote-endpoint", "x") == fdt(tree, receiver, "phandle", "x")
             and fdt(tree, receiver, "remote-endpoint", "x") == fdt(tree, sender, "phandle", "x"),
             f"Missing reciprocal route for {sensor} on CSIPHY{phy}")
        if phy == 3:
            need(fdt(tree, bus, "clock-frequency", "u") == "100000", "Unexpected CAM3 CCI clock")
            children = subprocess.check_output(["fdtget", "-l", tree, bus], text=True).splitlines()
            need("imx519@1a" not in children, "The IMX519 still claims CAM3")
        print(f"Validated {device} -> CSIPHY{phy}", flush=True)


def publish(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".q6a-camera-", delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def repair(esp, token, kernel, apply, backup_root=Path("/var/backups")):
    need((token, kernel) == ("RadxaOS", "7.0.11-7-qcom"), "Unexpected boot layout")
    images = esp / token / kernel
    catalog = images / "dtbo"
    entries = esp / "loader/entries"
    primary = entries / f"{token}-{kernel}.conf"
    prefix = f"/{token}/{kernel}/dtbo/"
    retired = {prefix + name: prefix + name + ".disabled" for name in RETIRED}
    original = primary.read_text()
    need(fields(original, "devicetree") == [f"/{token}/{kernel}/qcs6490-radxa-dragon-q6a.dtb"],
         "Unexpected base device tree path")
    selected = fields(original, "devicetree-overlay")
    desired = [path for path in selected if path not in retired]
    catalog_order = sorted(path.name for path in catalog.glob("*.dtbo") if path.name not in RETIRED)
    need(len(desired) == len(catalog_order) and set(desired) == {prefix + name for name in catalog_order},
         "Unexpected enabled overlay catalog")
    need(CAMERA_OVERLAYS.issubset(catalog_order), "Missing required camera overlay")
    entry_order = [path.removeprefix(prefix) for path in desired]
    # Keep the EFI order and also check a rebuild from the active catalog.
    orders = [entry_order]
    if catalog_order != entry_order:
        orders.append(catalog_order)
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / "three-cameras.dtb"
        for order in orders:
            subprocess.run(["fdtoverlay", "-i", images / "qcs6490-radxa-dragon-q6a.dtb", "-o", candidate,
                            *(catalog / name for name in order)], check=True)
            validate(candidate)

    updates = {}
    for entry in entries.glob("*.conf"):
        before = entry.read_text()
        if entry == primary:
            line = "devicetree-overlay " + " ".join(desired) + "\n"
            after = "".join(line if part.split()[:1] == ["devicetree-overlay"] else part
                            for part in before.splitlines(keepends=True))
            need(fields(after, "devicetree-overlay") == desired, "Unexpected overlay entry layout")
        else:
            after = edit_overlays(before, lambda field: retired.get(field, field))
        if after != before:
            updates[entry] = after.encode()

    archives = {}
    for name in RETIRED:
        source = catalog / name
        archived = catalog / f"{name}.disabled"
        if source.exists():
            contents = source.read_bytes()
            need(not archived.exists() or archived.read_bytes() == contents, f"Conflicting backup {archived}")
            archives[source] = (archived, contents)
        else:
            need(archived.is_file(), f"Missing saved overlay for {name}")

    if not updates and not archives:
        print("The three-camera boot selection is already configured.")
        return
    if not apply:
        for path in (*updates, *archives):
            print(f"Would update {path.relative_to(esp)}")
        return

    backup = Path(tempfile.mkdtemp(prefix="q6a-three-cameras-", dir=backup_root))
    for path in (*updates, *archives):
        shutil.copyfile(path, backup / path.name)
    os.sync()
    print(f"Backed up original entry and overlays to {backup}", flush=True)
    for archived, contents in archives.values():
        if not archived.exists():
            publish(archived, contents)
    for entry, content in updates.items():
        publish(entry, content)
    for source in archives:
        source.unlink()
    need(sorted(path.name for path in catalog.glob("*.dtbo")) == catalog_order,
         "Overlay catalog changed unexpectedly")
    os.sync()
    print("Restored the three-camera selection. The alternate IMX519 entries use the saved overlays.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the validated selection to EFI")
    args = parser.parse_args()
    need(os.geteuid() == 0 and b"radxa,dragon-q6a" in COMPATIBLE.read_bytes().split(b"\0") and ESP.is_mount(),
         "Run as root on the Q6A with its EFI partition mounted")
    with Path("/run/lock/q6a-imx296.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        repair(ESP, Path("/etc/kernel/entry-token").read_text().strip(), os.uname().release, args.apply)


if __name__ == "__main__":
    main()
