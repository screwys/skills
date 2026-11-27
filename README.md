# skills

My skills that I use across my projects. This all started because gtk4-broadway kept getting broken for my needs (is also deprecated so better to use something else anyway) so this does wonders for checking GTK apps. Android emulator skill just makes things way easier.

- `android-emulator`: boots the Android emulator headless, installs the project's app and drives it
  (`tree`, `tap`, `shot`, `log`). Settings: `.local/emu.toml` in the project's main checkout.
- `headless-gui`: builds a Linux desktop app and runs it in a private headless mutter with its own
  D-Bus, PipeWire and accessibility bus, then drives it (`tree`, `click`, `shot`, `type`, Orca
  `speech`). Settings: `.local/gui.toml`, with an optional hooks module for profile data.

Each script's `--help` lists its commands and settings.

## homelab

- `rescue`: low-quality localsend + ssh. easy file sharing for VMs, and also runs and checks work on a paired machine or VM through
  [Rescue](https://github.com/screwys/rescue),
- `caldav`: adds and edits events and todos on my Radicale server with `plann`.
- `local-credentials`: works with secrets in a dedicated Proton Pass vault through `pass-cli`

## Install

Clone the repository and link the skill folders into `skills` folder of your project or harness.
