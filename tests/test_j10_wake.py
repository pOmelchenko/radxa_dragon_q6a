"""Offline tests. Never open input devices or change a host service."""
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

if os.name != "posix":
    raise unittest.SkipTest("The target uses POSIX input APIs")

BASE = Path(__file__).resolve().parents[1] / "tools/target/linux/j10-wake"


def module(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


w = module("j10_wake")
m = module("manage")
LOCK = w.Seat("2", "desktop", "yes", "no")
PANEL = Path("/mock-panel")
SENSOR = (Path("/mock-sensor"), 7)


class WakeTest(unittest.TestCase):
    def seat(self, **args):
        props = dict(Class="user", Name="user", Seat="seat0", Active="yes", Type="wayland",
                     Remote="no", IdleHint="no", LockedHint="yes")
        props.update(args)
        with patch.object(w, "run", side_effect=["2", "\n".join(f"{k}={v}" for k, v in props.items())]):
            return w.local_seat()

    def test_local_sessions(self):
        self.assertEqual(self.seat(), LOCK)
        self.assertEqual(self.seat(LockedHint="no").kind, "desktop")
        self.assertEqual(self.seat(Class="greeter", Name="gdm").kind, "GDM")
        for change in (dict(Type="tty"), dict(Type="x11"), dict(Active="no"), dict(Remote="yes"),
                       dict(Class="greeter"), dict(Seat="seat1"), dict(LockedHint="")):
            self.assertIsNone(self.seat(**change))

    def test_event_filter(self):
        down = w.EVENT.pack(1, 0, w.EV_KEY, w.BTN_TOUCH, 1)
        up = w.EVENT.pack(1, 85000, w.EV_KEY, w.BTN_TOUCH, 0)
        long_up = w.EVENT.pack(1, 800001, w.EV_KEY, w.BTN_TOUCH, 0)
        drop = w.EVENT.pack(1, 100, w.EV_SYN, 3, 0)
        unrelated = w.EVENT.pack(1, 100, w.EV_KEY, w.KEY_WAKEUP, 1)
        for data, expected in ((down + up, True), (down + long_up, False),
                               (down + drop + up, False), (unrelated + up, False),
                               (up + down, False)):
            ev = io.BytesIO(data)
            with patch.object(w.select, "select", return_value=([ev], [], [])), \
                    patch.object(w, "state", side_effect=[w.OFF, w.OFF, w.ON]), \
                    patch.object(w, "local_seat", return_value=LOCK):
                self.assertEqual(w.read_tap(ev, PANEL, LOCK), expected)

    def test_lit_screen_does_not_open_touch(self):
        with patch.object(w, "state", return_value=w.ON), patch("builtins.open") as opened:
            w.handle_blank(PANEL, SENSOR, None, LOCK)
            opened.assert_not_called()

    def test_abort_before_read_when_display_or_seat_changes(self):
        for seat, state in ((LOCK, w.ON), (None, w.OFF), (LOCK._replace(session="3"), w.OFF)):
            ev = Mock()
            with patch.object(w.select, "select", return_value=([ev], [], [])), \
                    patch.object(w, "state", side_effect=[w.OFF, state]), \
                    patch.object(w, "local_seat", return_value=seat):
                self.assertFalse(w.read_tap(ev, PANEL, LOCK))
                ev.read.assert_not_called()

    def attempt(self, seat, states, initial=LOCK):
        dev = io.BytesIO()
        with patch("builtins.open"), patch.object(w.os, "fstat", return_value=Mock(st_rdev=7)), \
                patch.object(w, "report"), patch.object(w, "read_tap", return_value=True), \
                patch.object(w, "sensor", return_value=SENSOR), \
                patch.object(w, "display", return_value=PANEL), \
                patch.object(w, "local_seat", return_value=seat), \
                patch.object(w, "state", side_effect=states):
            w.handle_blank(PANEL, SENSOR, dev, initial)
        return [e[2:] for e in w.EVENT.iter_unpack(dev.getvalue())]

    def test_only_one_wake_pair(self):
        expected = [(1, 143, 1), (0, 0, 0), (1, 143, 0), (0, 0, 0)]
        for seat in (LOCK, LOCK._replace(locked="no"), LOCK._replace(kind="GDM")):
            self.assertEqual(self.attempt(seat, [w.OFF, w.OFF, w.ON],
                                          initial=seat._replace(idle="yes")), expected)
        with patch.object(w.time, "monotonic", side_effect=[0, 6]):
            self.assertEqual(self.attempt(LOCK, [w.OFF, w.OFF]), expected)

    def test_cancel_stale_tap(self):
        for changed in (None, LOCK._replace(locked="no"), LOCK._replace(session="3"),
                        LOCK._replace(kind="GDM")):
            self.assertEqual(self.attempt(changed, [w.OFF]), [])
        self.assertEqual(self.attempt(LOCK, [w.OFF, w.ON]), [])


class MigrationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name).resolve()
        old = [b"old code", b"old unit"]
        env = patch.multiple(m, UNITS=d / "system", HELPER=d / "bin/old.py",
                             MODULES=d / "modules/test.conf", PREVIOUS=d / "state/previous",
                             LINK=d / "system/wants" / m.NAME, active=lambda unit: unit == m.NAME,
                             preflight=Mock(), systemctl=Mock(return_value="active"),
                             GREETER_HASHES=tuple(hashlib.sha256(b).hexdigest() for b in old))
        env.start()
        self.addCleanup(env.stop)
        self.new = m.payload()
        self.old = {**self.new, m.HELPER: old[0], m.UNITS / m.NAME: old[1]}
        for path, data in self.old.items():
            m.write_new(path, data)
        m.write_new(m.PREVIOUS, m.LEGACY[0].encode())
        m.LINK.parent.mkdir()
        m.LINK.symlink_to(m.UNITS / m.NAME)

    def check_version(self, version):
        self.assertEqual({p: p.read_bytes() for p in version}, version)
        self.assertEqual(m.PREVIOUS.read_text(), m.LEGACY[0])
        self.assertTrue(m.LINK.is_symlink())

    def test_update_revert(self):
        m.update()
        self.check_version(self.new)
        m.update(revert=True)
        self.check_version(self.old)
        m.update()
        self.check_version(self.new)

    def test_corrupt_backup(self):
        m.update()
        (m.PREVIOUS.parent / "greeter-only" / m.HELPER.name).write_bytes(b"changed")
        with self.assertRaises(RuntimeError):
            m.update(revert=True)
        self.check_version(self.new)

    def test_custom_file_not_overwritten(self):
        m.HELPER.write_bytes(b"custom")
        with self.assertRaises(RuntimeError):
            m.update()
        m.systemctl.assert_not_called()
        self.assertEqual(m.HELPER.read_bytes(), b"custom")

    def test_failed_restart_restores_original(self):
        m.systemctl.side_effect = ["", RuntimeError("restart failed"), "", ""]
        with self.assertRaisesRegex(RuntimeError, "restart failed"):
            m.update()
        self.check_version(self.old)

    def test_install_and_rollback_each_previous_service(self):
        m.LINK.unlink()
        m.PREVIOUS.unlink()
        for path in self.old:
            path.unlink()
        for helper in m.LEGACY:
            with self.subTest(helper=helper):
                running = {helper}

                def systemctl(action, *args):
                    if action == "show" and "LoadState" in args:
                        return "loaded" if (m.UNITS / m.NAME).exists() else "not-found"
                    if action == "enable":
                        m.LINK.symlink_to(m.UNITS / m.NAME)
                    if action == "disable":
                        m.LINK.unlink()
                    if action == "start":
                        self.assertFalse(running)
                        running.add(args[0])
                    if action == "stop":
                        running.remove(args[0])
                    return ""

                with patch.object(m, "systemctl", systemctl), patch.object(m, "active", running.__contains__):
                    m.install()
                    self.assertEqual(running, {m.NAME})
                    self.assertEqual(m.PREVIOUS.read_text(), helper)
                    self.assertTrue(m.LINK.is_symlink())
                    m.rollback()
                    self.assertEqual(running, {helper})
                    self.assertFalse(m.LINK.is_symlink())
                    self.assertFalse(m.PREVIOUS.exists())
                    self.assertFalse(any(path.exists() for path in self.new))
