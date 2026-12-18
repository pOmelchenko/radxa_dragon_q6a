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

Use the status and the physical image together. At each of GDM, a locked
desktop and an unlocked desktop, wait for a natural blank, tap once and
check that the appropriate image appears. Confirm a locked session stays
locked. Repeat after a short second blank and after a cold start. Confirm
the same behavior with the network disconnected and a local recovery
method available. A software report of DSI on cannot establish visible
output. Test the LED backlight separately. System suspend is outside scope.

To undo a pilot update, run `sudo /usr/bin/python3 -I -B manage.py revert`.
To remove J10 wake entirely, use `sudo /usr/bin/python3 -I -B manage.py rollback`
from the package matching the currently installed files. This restores the
previous wake services recorded during the first installation.

## Evidence

The [Q6A validation record](../../../../docs/reference/validation/j10-wake-2026-12-18.md)
separates the greeter prototype from the installed desktop test.
[Issue 12](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/12)
tracks the remaining physical checks.
