---
name: android-emulator
description: "Local Android emulator for app checks: start, drive, screenshot, stop, build and install; Android Auto and Android Automotive media checks; reproducing a reported Android or Auto failure before reading upstream docs. Physical phone installs only per project instructions."
---

# Android Emulator

Do Android launch, crash and UI checks on the emulator, not a phone, through `scripts/emu.py` in this
skill's folder; `--help` lists the commands and the project's settings in `android-emulator.toml`,
which lives in the repo's root or a folder right below it. `--device NAME` before a command drives a
second kind of device named there (a TV), on its own emulator.
It boots the emulator headless when a command needs it, shuts it down after 15 idle minutes and only
ever talks to the emulator. Never start, stop or `adb` it by hand.

- `emu.py install` runs the project's install command, then opens the app. A project without
  `android-emulator.toml` gets one before the first install, in a folder the repo ignores unless it
  should be shared: the AVD, the app's package id and the command
  that builds and installs it on `$ANDROID_SERIAL`.
- Find and press things with `tree` and `tap TEXT`. Read a `shot` (`--crop` for a detail) only for
  the look, and delete the PNGs when done.
- Every session and project shares the one emulator: one app, one screen. When `emu.py` notes another
  session on it, another build may be installed; install yours again before trusting what you see.
- Its app data is disposable but kept between checks, so state set up once (sources, sign-ins,
  settings) is there for the next: clear it (`emu.py adb shell pm clear …`) without asking only when
  a check needs a first run.
- Missing app state is setup, not a blocker: add it once (a local server through `10.0.2.2`, sample
  files with `emu.py adb push`), through the app's own API where the project gives a way in, and
  finish the check instead of reporting it.
- The emulator doesn't replace a phone the project names, and nothing here installs on one. Never
  screenshot, dump or drive a phone's UI.

An x86_64 AVD's config needs `hw.gpu.enabled=yes` and `hw.gpu.mode=host`: with the avdmanager
defaults it exits silently during cold boot, and `-gpu swiftshader*` crashes at startup. Host GPU mode
takes the desktop session's `DISPLAY`. It uses about 4 GB of RAM, so don't run it next to another
heavy build.

Android Automotive (an Auto media check) is a `[devices.auto]` AVD from an `android-automotive`
image. Its driver is Android user 10 (`am get-current-user`), so an app installed only for user 0
needs `emu.py adb shell pm install-existing --user 10 PACKAGE`. Its media app shows one source:
`adb shell am start -a android.car.intent.action.MEDIA_TEMPLATE --es
android.car.intent.extra.MEDIA_COMPONENT PACKAGE/SERVICE`.

Phone Android Auto is the phone AVD plus `emu.py headunit`, which runs the SDK's desktop head unit
with no window (never on the desktop's display) and takes its console lines, `screenshot` and `tap`
included. Android Auto there needs the `SYSTEM_AUTOMOTIVE_PROJECTION` role, which only a system app
named by `config_systemAutomotiveProjection` gets, and Play services for its TLS: an AOSP image
needs `emulator_args = ["-writable-system"]`, Android Auto in `/system/priv-app` with a
privapp-permissions file and a config overlay.
A Google Play image has all of it.
