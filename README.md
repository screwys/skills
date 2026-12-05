# skills

My skills that I use across my projects. `qemu-vm` makes developing cross-platform apps much much easier.  `headless-gui` is particularly useful for GTK apps because gtk4-broadway kept getting broken for my needs (is also deprecated so better to use something else anyway). 



## general purpose
- `qemu-vm`: boots local QEMU VMs (macOS, Windows, anything with a QMP socket) headless and drives
  their screen (`shot`, `click`, `key`, `type`, `password`), with commands over SSH. `keymap probe`/`learn` measure
  a guest's keyboard layout so `type` works on any layout. Can also sync project folders to VMs. Settings: `config.toml` in the skill's
  folder. Includes an unattended Windows 11 setup (key-only SSH, autologin, telemetry and ads off) and vGPU setup for MacOS; `update-reims.py` pulls, builds and installs reims-vgpu again, in a toolbox where `config.toml` names one.
- `headless-gui`: builds a Linux desktop app and runs it in a private headless mutter with its own
  D-Bus, PipeWire and accessibility bus, then drives it (`tree`, `click`, `shot`, `type`, Orca
  `speech`). Settings: the repo's `headless-gui.toml` (root or a folder right below it), with an
  optional hooks module for profile data.
- `android-emulator`: boots the Android emulator headless, installs the project's app and drives it
  (`tree`, `tap`, `shot`, `log`). Also works for TVs/Android Auto. Settings: the repo's `android-emulator.toml` (root or a folder right
  below it).

Each script's `--help` lists its commands and settings.

## homelab

- `rescue`: low-quality localsend + ssh. easy file sharing for VMs, and also runs and checks work on a paired machine or VM through
  [Rescue](https://github.com/screwys/rescue)
- `caldav`: adds and edits events and todos on my Radicale server with `plann`.
- `local-credentials`: works with secrets in a dedicated Proton Pass vault through `pass-cli`

## Install

Clone the repository and link the skill folders into `skills` folder of your project or harness.
