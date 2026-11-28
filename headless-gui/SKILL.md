---
name: headless-gui
description: "Use when a Linux desktop app's look or interaction needs checking: building it, running it in a private headless compositor, screenshotting it, listing and pressing its widgets, typing into it, or reading what a screen reader says. Not for web pages, which belong in a browser."
---

# Headless GUI

Run and drive the project's desktop app through `scripts/gui.py` in this skill's folder; `--help`
lists the commands and the project's settings in `headless-gui.toml`, which lives in the repo's root
or a folder right below it. Each Claude session gets its own run (headless mutter with its own D-Bus,
PipeWire, accessibility bus and XDG folders), so it never touches the desktop or another session. It
needs mutter, pipewire, wireplumber, at-spi2-core, dbus-run-session and PyGObject with GStreamer,
Atspi and Gdk 4.

- A project without `headless-gui.toml` gets one first, in a folder the repo ignores unless it should
  be shared: its build commands and the app's command line.
  Code goes in a hooks module only where a setting can't say it, such as seeding the profile with
  data or serving a helper.
- `start` and `restart` build the app themselves. Stop a run with `gui.py stop`, never `pkill`.
- Find and press things with `tree` and `click LABEL`; read a `shot` (`--crop` for a detail) only for
  the look, and delete the PNGs when done.
- A control needs a name and, when it stays on or off, a state: `tree` shows a nameless one as `''`,
  and `start --orca` with `speech` prints what the screen reader says for it.
- GTK is the tested toolkit. Other toolkits work once they expose AT-SPI on Wayland, through the
  settings' `[env]`.
