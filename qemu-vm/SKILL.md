---
name: qemu-vm
description: "Use when a check needs another OS on this machine: starting, driving, screenshotting or stopping a local QEMU VM (macOS, Windows or another guest) listed in this skill's config.toml, running commands in it, or installing and checking an app there. Not for physical machines or CI runners."
---

# QEMU VM

Drive the VMs listed in `config.toml` in this skill's folder through `scripts/vm.py`; `--help` lists
the commands and the config format. `vm.py VM start` boots one headless and returns once its desktop
session is up; `vm.py VM stop` when you are done, since each VM holds its RAM. Running two at once can
push the host into swap, and a swapped-out guest stops answering. A VM's launcher run without
arguments is the user's windowed launch; `start` uses a VM that is already running, window or not.

- Run commands with `ssh <host>` from its config. Guests are set up for key login and passwordless
  admin rights, so nothing prompts. Never type a password into a guest; if a prompt wants one, the
  user types it.
- `type` goes through the guest's layout in `keys/VM.json`, US without one. For another layout: start
  a capture in the guest (a terminal running `cat > FILE`), run `keymap probe`, end the capture, copy
  the file back over ssh and run `keymap learn FILE`.
- A guest without a GPU renders in software: animations take seconds, and GTK apps' default renderer
  stalls each launch while shaders compile on the CPU. Start them there with `GSK_RENDERER=cairo`
  unless the check is about GPU rendering.
- Guests start at volume 0, unmuted. For a sound check raise the volume, set it back to 0 afterwards,
  and ask the user whether they heard it.

## macOS guests

- They are Intel Macs: Tahoe 26 is the last macOS for Intel, and arm64 binaries don't run.
- [reims-vgpu](https://github.com/steelbrain/reims-vgpu) gives them a Metal GPU on the host's Vulkan
  driver (macOS 26.4+, Linux 7.2+). Its `scripts/install-ctl.sh` builds its QEMU (inside a toolbox on
  an immutable host). `reims-ctl create NAME --disk DISK --disk-mode in-place` adopts a disk; its
  OpenCore image must present the disk's old Mac (`reims-util opencore --serial … --mlb … --uuid …
  --rom …`, plus `reims-ctl`'s `--add-kext` set), or macOS reruns Setup Assistant. `reims-ctl command
  NAME` is the launcher: add the ssh `hostfwd`, put `-qmp` beside it, and set `REIMS_VGPU_WINDOW=0`
  for headless.
- Homebrew's installer refuses Intel. A clone in `/usr/local/Homebrew` with `brew` linked into
  `/usr/local/bin` works unsupported: casks install, formulae build from source. Non-login ssh shells
  lack `/usr/local/bin`; use `zsh -lc '…'`.
- Gatekeeper's "Not Opened" and "Open “X”?" dialogs default to Move to Trash, so never press Return
  in them; run `xattr -dr com.apple.quarantine` on an unnotarized app before its first launch.
- The scroll wheel may not register; click the scroll bar track. Set the volume with
  `osascript -e 'set volume output volume 50'`. A virtio sound device comes up at full volume every
  boot, so a LaunchAgent running `osascript -e 'set volume output volume 0'` at login keeps it at 0.
- A stop in the first minute after boot stalls; `stop` forces power-off after 60 s. A hung
  WindowServer ends in a kernel panic ("NMIPI … cross-call timeout") and a reboot: a VM limit.
- An OpenCore picker that is shown (`reims-util opencore --show-picker`) boots its default after a
  few seconds and any key stops the countdown, so send `key left` every 0.2 s through a reboot to
  hold it, then pick Recovery: a root shell with no password and the data volume under `/Volumes`,
  for repairing SSH or sudo. Hidden, it ignores keys sent over QMP.

## Windows guests

- `setup/windows/` holds an unattended setup for an official Windows 11 ISO: `autounattend.xml` and
  `firstboot.ps1` go on a second CD (`xorriso -as mkisofs -J -r -o unattend.iso DIR`) next to the
  ISO. It makes a local `admin` with no password and automatic login, then enables key-only OpenSSH
  with PowerShell as its shell, no sleep or lock screen and no automatic update restarts, volume 0,
  and turns off telemetry, ads, suggestions, Bing search, Copilot and Recall and removes the
  preinstalled promo apps. Put the public key into `firstboot.ps1` and the layout into `InputLocale`
  first.
- The ISO's "Press any key to boot from CD" prompt needs a key within seconds; once Setup's screen
  shows, a Space presses its focused Cancel button, so stop sending keys before then.
- Raise the volume for a sound check with the taskbar's volume slider.
