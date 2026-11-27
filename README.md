# skills

My skills that I use across my projects. This all started because gtk4-broadway kept getting broken for my needs (is also deprecated so better to use something else anyway) so this does wonders for checking GTK apps. Android emulator skill just makes things way easier.

- `android-emulator`: boots the Android emulator headless, installs the project's app and drives it
  (`tree`, `tap`, `shot`, `log`). Settings: `.local/emu.toml` in the project's main checkout.
- `headless-gui`: builds a Linux desktop app and runs it in a private headless mutter with its own
  D-Bus, PipeWire and accessibility bus, then drives it (`tree`, `click`, `shot`, `type`, Orca
  `speech`). Settings: `.local/gui.toml`, with an optional hooks module for profile data.

Each script's `--help` lists its commands and settings.

## My setup

These are written for my machines and servers, and show how I scope an agent's access:

- `caldav`: adds and edits events and todos on my Radicale server with `plann`, touching only
  the items a request names.
- `local-credentials`: works with secrets in a dedicated Proton Pass vault through `pass-cli`
  without ever printing them.
- `rescue`: runs and checks work on a paired machine or VM through
  [Rescue](https://github.com/screwys/rescue), only when asked.

## Install

Clone the repository and link the skill folders into `skills` folder of your project or harness.
