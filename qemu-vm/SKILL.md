---
name: qemu-vm
description: "Check things on another OS in a local QEMU VM from this skill's config.toml (macOS, Windows, others): start, drive, screenshot, run commands, build Rufin, install apps. Not physical machines or CI."
---

# QEMU VM

Drive the VMs in this skill's `config.toml` through `scripts/vm.py`; `--help` lists the commands and
the config format. `stop` a VM when you are done and run one at a time: each holds its RAM, and a
guest the host swaps out stops answering. Building or repairing a VM: `setup/README.md`; updating
reims-vgpu: `scripts/update-reims.py`.

- Run commands with `ssh <host>` from its config. When a guest prompt asks for a password, focus it
  and run `vm.py VM password` yourself.
- Copy a git checkout in with `vm.py VM sync DIR`, not scp, and run its commands with `vm.py VM run`.
  Rufin's toolchain and builds go through its checkout's `.local/scripts/vm-build.py`; its `controller`
  attaches the guest's Rufin to `scripts/check.py --run VM api`, so set up and read state through the
  API and click only for what the OS shell itself does.
- Guests start at volume 0. For a sound check raise it (macOS: `osascript -e 'set volume output
  volume 50'`; Windows: the taskbar's slider), set it back afterwards and ask the user what they heard.

## macOS guests

- They are Intel Macs on macOS 26, the last for Intel: arm64 binaries don't run.
- Homebrew there is an unsupported install in `/usr/local`: casks work, formulae build from source.
  Non-login ssh shells lack `/usr/local/bin`; use `zsh -lc '…'`.
- Gatekeeper's "Not Opened" and "Open “X”?" dialogs default to Move to Trash, so never press Return
  in them; run `xattr -dr com.apple.quarantine` on an unnotarized app before its first launch.
- macOS ignores the wheel of QEMU's USB tablet; click the scroll bar track.
- A hung WindowServer ends in a kernel panic ("NMIPI … cross-call timeout") and a reboot: a VM limit,
  not the app's fault.

## Windows guests

- A Guesthouse machine on the host's AMD card (GPU-PV), started and stopped through `vm.py`; its
  screen and input go through Guesthouse's helper, not QMP.
- `type` sends ASCII on the guest's US layout; `key` has no names for punctuation, Print or keypad
  Enter, so type those characters instead.
- ssh sessions run in session 0, off the desktop: start a GUI app in admin's session with a
  scheduled task (`schtasks /Create … /IT`, then `/Run`), never with `/RL HIGHEST`.
