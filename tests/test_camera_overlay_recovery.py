"""Exercise camera recovery with a temporary EFI partition and real DT overlays."""

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


KERNEL = "7.0.11-7-qcom"
PREFIX = f"/RadxaOS/{KERNEL}/dtbo/"
CAM1 = "q6a-cam1-innomaker-imx296.dtbo"
CAM2 = "ar0234-cam2.dtbo"
CAM3 = "ar0234-cam3-100khz.dtbo"
LEGACY_DISPLAY = "q6a-btt-tft50-display.dtbo"
LEGACY_POWER = "q6a-btt-tft50-power.dtbo"
UNIFIED_DISPLAY = "q6a-btt-pi-tft50-v21.dtbo"


def compile_tree(path, source):
    subprocess.run(["dtc", "-@", "-q", "-O", "dtb", "-o", path], input=source, text=True, check=True)


def overlay(fragments):
    return "/dts-v1/; /plugin/;\n" + fragments


def camera(bus, sensor, compatible, phy):
    clock = "clock-frequency = <100000>;" if phy == 3 else ""
    return overlay(f"""
        &{bus} {{ {clock}
            {sensor} {{ compatible = "{compatible}";
                port {{ tx: endpoint {{ remote-endpoint = <&rx>; }}; }};
            }};
        }};
        &camss {{ ports {{ port@{phy} {{ reg = <{phy}>;
            rx: endpoint {{ remote-endpoint = <&tx>; }};
        }}; }}; }};
    """)


@unittest.skipUnless(os.name == "posix" and all(shutil.which(tool) for tool in ("dtc", "fdtoverlay", "fdtget")),
                     "Requires POSIX device-tree tools")
class CameraOverlayRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/target/linux/restore-three-camera-overlays.py"
        spec = importlib.util.spec_from_file_location("recover_q6a_cameras", path)
        cls.recovery = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.recovery)

    def make_efi(self, selected):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.esp = root / "efi"
        self.backups = root / "backups"
        self.backups.mkdir()
        images = self.esp / "RadxaOS" / KERNEL
        self.catalog = images / "dtbo"
        self.catalog.mkdir(parents=True)
        self.base = images / "qcs6490-radxa-dragon-q6a.dtb"
        compile_tree(self.base, """
            /dts-v1/;
            / { compatible = "radxa,dragon-q6a";
                camss: isp { ports { #address-cells = <1>; #size-cells = <0>; }; };
                cci0_i2c0: i2c-a {};
                cci1_i2c0: i2c-b {};
                cci1_i2c1: i2c-c {};
                panel: display {};
            };
        """)
        sensor, clock = self.recovery.RETIRED
        overlays = {
            CAM1: camera("cci0_i2c0", "camera@1a", "sony,imx296", 0),
            CAM2: camera("cci1_i2c0", "ar0234@10", "onnn,ar0234cs", 2),
            CAM3: camera("cci1_i2c1", "ar0234@10", "onnn,ar0234cs", 3),
            sensor: camera("cci1_i2c1", "imx519@1a", "sony,imx519", 3),
            clock: overlay("&cci1_i2c1 { clock-frequency = <100000>; };"),
            LEGACY_DISPLAY: overlay('&panel { compatible = "raspberrypi,7inch-dsi"; };'),
            LEGACY_POWER: overlay("&panel { lcd-powered; };"),
            UNIFIED_DISPLAY: overlay('&panel { compatible = "raspberrypi,7inch-dsi"; lcd-powered; };'),
        }
        for name in (*selected, sensor, clock):
            compile_tree(self.catalog / name, overlays[name])
        entries = self.esp / "loader/entries"
        entries.mkdir(parents=True)
        self.primary = entries / f"RadxaOS-{KERNEL}.conf"
        self.alternate = entries / "keep-imx519.conf"
        original_order = [*selected[:1], sensor, *selected[1:], clock]
        self.primary.write_text(f"title Board\ndevicetree /RadxaOS/{KERNEL}/{self.base.name}\n"
                                f"devicetree-overlay {' '.join(PREFIX + name for name in original_order)}\n")
        self.alternate.write_text(f"title Keep IMX519\ndevicetree-overlay {PREFIX}{sensor}\n")

    def snapshot(self):
        return {path: path.read_bytes() for path in self.esp.rglob("*") if path.is_file()}

    def repair(self, apply):
        with contextlib.redirect_stdout(io.StringIO()):
            self.recovery.repair(self.esp, "RadxaOS", KERNEL, apply, self.backups)

    def verify_display_preserved(self, selected):
        self.make_efi(selected)
        before = self.snapshot()
        self.repair(apply=False)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list(self.backups.iterdir()), [])

        self.repair(apply=True)
        self.assertEqual(self.recovery.fields(self.primary.read_text(), "devicetree-overlay"),
                         [PREFIX + name for name in selected])
        self.assertEqual({path.name for path in self.catalog.glob("*.dtbo")}, set(selected))
        for name in selected:
            path = self.catalog / name
            self.assertEqual(path.read_bytes(), before[path])
        for name in self.recovery.RETIRED:
            self.assertEqual((self.catalog / f"{name}.disabled").read_bytes(), before[self.catalog / name])
        self.assertIn(f"{PREFIX}{self.recovery.RETIRED[0]}.disabled", self.alternate.read_text())
        backup, = self.backups.iterdir()
        self.assertEqual((backup / self.primary.name).read_bytes(), before[self.primary])

        after = self.snapshot()
        self.repair(apply=True)
        self.assertEqual(self.snapshot(), after)
        self.assertEqual(list(self.backups.iterdir()), [backup])

    def test_keeps_legacy_display_and_power_pair(self):
        self.verify_display_preserved([CAM2, CAM3, LEGACY_DISPLAY, LEGACY_POWER, CAM1])

    def test_keeps_unified_display_in_efi_order(self):
        self.verify_display_preserved([UNIFIED_DISPLAY, CAM2, CAM3, CAM1])

    def test_rejects_an_active_overlay_missing_from_efi_entry(self):
        self.make_efi([CAM2, CAM3, LEGACY_DISPLAY, LEGACY_POWER, CAM1])
        compile_tree(self.catalog / "unlisted.dtbo", overlay("&panel { unexpected; };"))
        before = self.snapshot()
        with self.assertRaisesRegex(SystemExit, "Unexpected enabled overlay catalog"):
            self.repair(apply=True)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list(self.backups.iterdir()), [])
