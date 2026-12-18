# Wake the Q6A display with a tap on J10

This experimental system service runs on the Q6A while Linux is awake. It
needs no network, desktop extension or change to the idle timer. It supports
a single connected DSI panel and the local Wayland seat. It leaves screen
locking, authentication, fading and backlight control to the desktop and
display driver.

The helper waits for DRM to report both `Off` and `disabled`. A black image
with DRM still on stays under desktop control. For the active GDM greeter
or local user session, the helper watches contact down and up on the J10
touchscreen. It does not grab input, record coordinates or replay touches.
A contact released within 800 ms requests one `KEY_WAKEUP` press and release
through a local wake-only uinput device. A seat or lock transition cancels a
pending gesture. The helper does not require an idle hint to start listening.

## Installation

Use the three files in this directory together on a Q6A with Python 3,
systemd, a J10 touchscreen exposing BTN_TOUCH and the uinput module loaded.
Use a trusted copy on the board. The installer will run as root. If
`/dev/uinput` is missing, load the module with `sudo modprobe uinput`.
Run the check from the directory on the board before installing.

```sh
/usr/bin/python3 -I -B manage.py check
```

Choose one installation action.

| Starting state | Command |
| --- | --- |
| No J10 service | `sudo /usr/bin/python3 -I -B manage.py install` |
| Known greeter-only J10 pilot enabled and running | `sudo /usr/bin/python3 -I -B manage.py update` |

The first install records any active legacy helper and adds conditional
drop-ins so it stays inactive while J10 wake is enabled. The update checks
the installed files, saves the pilot in
`/var/lib/q6a-j10-touch-wake/greeter-only`, replaces the helper and unit,
and restarts only J10 wake. If the restart fails, the updater attempts to
restore the original pair. No reboot is required.

## Verification and recovery

```sh
systemctl show q6a-j10-touch-wake.service -p ActiveState -p UnitFileState -p StatusText
cat /sys/class/drm/card*-DSI-*/dpms /sys/class/drm/card*-DSI-*/enabled
loginctl show-session "$(loginctl show-seat seat0 -p ActiveSession --value)" -p Class -p LockedHint
```

After a natural blank, check the backlight and wait for the service to
report that it is armed. Tap once and wait five seconds without a second
touch. Record whether the image appears and a locked session stays locked.
DSI on alone cannot establish visible output.

On the 35H, recurring colored stripes were visible even with DSI
suspended. Check for light or patterns during the blank interval.
Do not switch off the shared 3.3 V rail to blank the panel. It also
supplies the GT911 touchscreen.

Test the first fade at GDM, the first blank after login and a short
repeat blank while locked separately. If the desktop can blank while
unlocked, record that case separately too. Keep the existing lock policy.
Record whether each run followed a restart or a cold start. System
suspend is outside scope.

To undo a pilot update, run `sudo /usr/bin/python3 -I -B manage.py revert`.
To remove J10 wake entirely, use `sudo /usr/bin/python3 -I -B manage.py rollback`
from the package matching the currently installed files. This restores the
previous wake services recorded during the first installation.

## Evidence

The [Q6A validation record](../../../../docs/reference/validation/j10-wake-2026-12-18.md)
distinguishes the 35H prototypes from the installed service on both
the 35H and TFT50.
[Issue 12](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/12)
records the scope and acceptance evidence.
