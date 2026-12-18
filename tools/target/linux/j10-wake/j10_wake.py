#!/usr/bin/env python3
"""Report a physical J10 tap as KEY_WAKEUP while the local DSI panel is off."""
import argparse
import contextlib
import fcntl
import os
from pathlib import Path
import select
import socket
import stat
import struct
import subprocess
import time
from typing import NamedTuple

# J10 on the Q6A. The panel and touch controller models are immaterial.
TOUCH = Path("/dev/input/by-path/platform-a94000.i2c-event")
OFF = ("Off", "disabled")
ON = ("On", "enabled")
EVENT = struct.Struct("@llHHi")
EV_SYN, EV_KEY, BTN_TOUCH, KEY_WAKEUP = 0, 1, 330, 143
# Linux asm-generic ioctl numbers on arm64, linux/uinput.h.
UI_SET_EVBIT, UI_SET_KEYBIT = 0x40045564, 0x40045565
UI_DEV_SETUP, UI_DEV_CREATE, UI_DEV_DESTROY = 0x405c5503, 0x5501, 0x5502
UI_GET_SYSNAME_64 = 0x8040552c
BUS_VIRTUAL = 6


def report(message, ready=False):
    print(message, flush=True)
    addr = os.getenv("NOTIFY_SOCKET")
    if addr:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            if addr.startswith("@"):
                addr = "\0" + addr[1:]
            sock.sendto((("READY=1\n" if ready else "") + "STATUS=" + message).encode(), addr)


def run(*args):
    return subprocess.check_output(args, timeout=8, text=True).strip()


def fields(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


class Seat(NamedTuple):
    session: str
    kind: str
    locked: str
    idle: str

    def same_target(self, other):
        # Idle can change during a tap. Do not carry it across a seat or lock change.
        return (other is not None and self.session == other.session
                and self.kind == other.kind and self.locked == other.locked)


def local_seat():
    session = run("/usr/bin/loginctl", "show-seat", "seat0", "-p", "ActiveSession", "--value")
    if not session:
        return None
    props = fields(run("/usr/bin/loginctl", "show-session", session,
                       "-p", "Name", "-p", "Active", "-p", "Class", "-p", "Seat",
                       "-p", "Remote", "-p", "Type", "-p", "IdleHint", "-p", "LockedHint"))
    required = dict(Active="yes", Seat="seat0", Remote="no", Type="wayland")
    if any(props.get(k) != v for k, v in required.items()):
        return None
    if props.get("Class") == "greeter" and props.get("Name") == "gdm":
        kind = "GDM"
    elif props.get("Class") == "user" and props.get("LockedHint") in ("yes", "no"):
        kind = "desktop"
    else:
        return None
    return Seat(session, kind, props.get("LockedHint", "unknown"), props.get("IdleHint", "unknown"))


def display():
    panels = [p for p in Path("/sys/class/drm").glob("card*-DSI-*")
              if (p / "status").read_text().strip() == "connected"]
    if len(panels) != 1:
        raise RuntimeError("Expected one connected DSI panel")
    return panels[0]


def state(panel):
    return tuple((panel / name).read_text().strip() for name in ("dpms", "enabled"))


def key_bits(bitmap):
    # sysfs prints native unsigned long words without padding the zeros.
    result = 0
    for word in bitmap.split():
        result = (result << 64) | int(word, 16)
    return result


def sensor():
    path = TOUCH.resolve(strict=True)
    props = fields(run("/usr/bin/udevadm", "info", "-q", "property", "-n", str(path)))
    sysdev = Path("/sys/class/input") / path.name
    keys = key_bits((sysdev / "device/capabilities/key").read_text())
    dev = path.stat()
    if (path.parent != Path("/dev/input") or not stat.S_ISCHR(dev.st_mode)
            or (os.major(dev.st_rdev), os.minor(dev.st_rdev)) !=
            tuple(map(int, (sysdev / "dev").read_text().split(":")))
            or "a94000.i2c" not in sysdev.resolve().parts
            or props.get("ID_INPUT_TOUCHSCREEN") != "1"
            or props.get("ID_SEAT", "seat0") != "seat0"
            or not keys & (1 << BTN_TOUCH)):
        raise RuntimeError("Expected a seat0 touchscreen with BTN_TOUCH on J10")
    return path, dev.st_rdev


@contextlib.contextmanager
def wake_button():
    # Use a wake-only device, with no pointer, ordinary keys or coordinates.
    with open("/dev/uinput", "wb", buffering=0) as dev:
        fcntl.ioctl(dev, UI_SET_EVBIT, EV_KEY)
        fcntl.ioctl(dev, UI_SET_KEYBIT, KEY_WAKEUP)
        setup = struct.pack("@HHHH80sI", BUS_VIRTUAL, 0, 0, 1, b"Q6A wake only", 0)
        fcntl.ioctl(dev, UI_DEV_SETUP, setup)
        fcntl.ioctl(dev, UI_DEV_CREATE)
        try:
            name = fcntl.ioctl(dev, UI_GET_SYSNAME_64, bytes(64)).split(b"\0")[0].decode()
            sysdev = Path("/sys/class/input") / name
            keys = (sysdev / "capabilities/key").read_text()
            if key_bits(keys) != 1 << KEY_WAKEUP:
                raise RuntimeError("Unexpected wake button capabilities")
            node = next(sysdev.glob("event*"))
            for _ in range(40):
                props = fields(run("/usr/bin/udevadm", "info", "-q", "property", "-p", str(node)))
                if props.get("ID_INPUT_KEY") == "1":
                    break
                time.sleep(0.1)
            if props.get("ID_INPUT_KEY") != "1" or props.get("ID_SEAT", "seat0") != "seat0":
                raise RuntimeError("Wake button did not register as a seat0 key device")
            time.sleep(1)
            yield dev
        finally:
            fcntl.ioctl(dev, UI_DEV_DESTROY)


def wake(dev):
    for value in (1, 0):
        packet = EVENT.pack(0, 0, EV_KEY, KEY_WAKEUP, value) + EVENT.pack(0, 0, EV_SYN, 0, 0)
        if dev.write(packet) != len(packet):
            raise OSError("Short wake event write")


def read_tap(ev, panel, seat):
    # Never grab the device. Only interpret contact boundaries, not position.
    pressed = None
    while state(panel) == OFF:
        readable = select.select([ev], [], [], 1.0)[0]
        if not seat.same_target(local_seat()) or state(panel) != OFF:
            return False
        if not readable:
            continue
        data = ev.read(64 * EVENT.size)
        if not data:
            raise OSError("J10 touchscreen disconnected")
        for sec, usec, kind, code, value in EVENT.iter_unpack(data):
            if (kind, code) == (EV_SYN, 3):  # SYN_DROPPED
                return False
            if (kind, code) != (EV_KEY, BTN_TOUCH):
                continue
            stamp = sec * 1_000_000 + usec
            if value == 1:
                pressed = stamp
            if value == 0 and pressed is not None:
                return 0 <= stamp - pressed <= 800_000
    return False


def handle_blank(panel, touch, dev, seat):
    if state(panel) != OFF:
        return
    path, number = touch
    with open(path, "rb", buffering=0) as ev:
        if os.fstat(ev.fileno()).st_rdev != number or sensor() != touch:
            raise RuntimeError("J10 touchscreen changed")
        report(f"Armed at {seat.kind}, DSI off, LockedHint={seat.locked}")
        if not read_tap(ev, panel, seat):
            return
    if display() != panel or sensor() != touch:
        return
    info = local_seat()
    if not seat.same_target(info) or state(panel) != OFF:
        return
    start = time.monotonic()
    wake(dev)
    report(f"Physical tap at {info.kind}, KEY_WAKEUP sent, initial IdleHint={info.idle}")
    # Never retry an input event. Observe software state separately from visible output.
    while time.monotonic() - start < 5:
        current = local_seat()
        if not seat.same_target(current):
            report("Seat or lock changed during wake")
            return
        if current.idle == "no" and state(panel) == ON:
            report(f"DSI on, {current.kind} active, LockedHint={current.locked}, "
                   f"after {time.monotonic() - start:.2f}s")
            return
        time.sleep(0.15)
    report("Wake unconfirmed after 5 seconds")


def watch(panel, touch, dev):
    report("J10 ready, waiting for DSI off on seat0", ready=True)
    while True:
        if state(panel) != OFF:
            time.sleep(0.1)
            continue
        seat = local_seat()
        if seat is None:
            time.sleep(1)
            continue
        handle_blank(panel, touch, dev, seat)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Read-only hardware and seat check")
    args = parser.parse_args()
    panel, touch = display(), sensor()
    if args.check:
        seat = local_seat()
        if not seat:
            raise SystemExit("Expected the local Wayland greeter or desktop")
        print(panel.name, *state(panel), seat.kind, "LockedHint=" + seat.locked, "J10", touch[0].name)
        return
    with wake_button() as dev:
        watch(panel, touch, dev)


if __name__ == "__main__":
    main()
