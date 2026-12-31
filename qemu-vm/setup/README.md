# Building and repairing VMs

A VM in `config.toml` is a QEMU launcher that runs QEMU with `-qmp unix:qmp.sock,server=on,wait=off`
in its folder and passes extra arguments on, or a Guesthouse machine. It needs a disk with
`discard=unmap` (so space the guest frees leaves the image), an ssh host with key login and
passwordless admin rights, automatic login, and its output volume at 0.

## macOS

[reims-vgpu](https://github.com/steelbrain/reims-vgpu) builds and runs it, with a Metal GPU on the
host's Vulkan driver (macOS 26.4+, Linux 7.2+). Its prebuilt release is in `~/reims-ctl`, where its
`scripts/get.sh` puts it; `reims-ctl doctor` checks the host and `reims-ctl update` updates it. Each
start puts the installed release's drivers into the VM's OpenCore image, so an update needs nothing
more.

- `reims-ctl create mac --macos 26 --offline --network false --prev-lang en-US:0 --disk-size 256G
  --cpus 8 --memory 8G --resolution 1920x1080 --ssh-port 2222`: the host downloads the newest macOS 26,
  much faster than the online installer does in the guest, and without a network nothing is sent
  before telemetry is off. Then `reims-ctl set mac --env SDL_VIDEO_DRIVER=wayland --audio-output off`:
  on a compositor without fifo-v1 (niri) SDL opens the window through XWayland, whose keyboard grab
  the compositor ignores, and the boot chime stays quiet during setup.
- `reims-ctl start mac --headless`. In Recovery's Utilities > Terminal (shift+cmd+T) run `sh
  /Volumes/Installer/install-macos.sh`, about 15 minutes. In Setup Assistant pick the region and
  keyboard layout `keys/macos.json` was measured on, untick
  analytics and Siri, decline everything else, FileVault too (it rules out automatic login), and make
  the account `admin`, its password typed by `vm.py macos password`.
- `reims-ctl send mac setup/macos/firstboot.sh ~/.ssh/macos_vm.pub`, then `sh
  /Volumes/Files/firstboot.sh` in the guest's Terminal; `vm.py macos password` answers its two
  password prompts. It sets up key login, passwordless `sudo`, automatic login, no sleep, volume 0 at
  login and no boot chime, and turns telemetry off. Safari's settings are closed to it: untick Search >
  search engine suggestions and Safari Suggestions, and Advanced > measurement of ad effectiveness.
- Shut it down, then `reims-ctl eject mac` and `reims-ctl set mac --network true --audio-output
  default`. Drop the old VM's host key: `ssh-keygen -R '[127.0.0.1]:2222'`.
- In `config.toml` the VM's `folder` is reims-ctl's VM directory, which holds `qmp.sock`, and `launch`
  is `["reims-ctl", "start", "mac", "--headless"]`. `vm.py macos sync` needs Homebrew's rsync; macOS's
  own refuses its filters.
- Homebrew's installer refuses Intel Macs since September 2026. The last revision that accepts them is
  commit `e078684^` of https://github.com/Homebrew/install: run its `install.sh` with
  `NONINTERACTIVE=1 HOMEBREW_NO_ANALYTICS=1`, once Apple's Command Line Tools are in (`touch
  /tmp/.com.apple.dt.CommandLineTools.installondemand.in-progress` makes `softwareupdate -l` list
  them), then `brew analytics off`. For prebuilt packages keep Homebrew and homebrew-core on an August
  2026 commit, the last with Intel bottles, and never `brew update`.
- After a `keymap learn`, check `\` in `keys/macos.json`: Terminal turns a typed `¥` into `\`, so the
  capture can take the key for `¥` for it.
- Repair: with the VM shut down, `reims-ctl update-opencore mac --boot-selection` has each start show
  the disks for a few seconds (any key stops the countdown; `key left` sent every 0.2 s catches it);
  pick Recovery.

## Windows

[Guesthouse](https://guesthouse.ruxn.com) builds and runs it, with the host's AMD card shared over
Hyper-V GPU-PV. It is installed in the `guesthouse` distrobox (fedora-toolbox, from its signed RPM
repository) and run as `distrobox enter guesthouse -- guesthouse-vm …`.

- `guesthouse-vm new windows --iso WIN11.iso --kind windows --user admin --amd-card CARD
  --amd-driver AMD-INSTALLER.exe --ssh on` (CARD is its address in `lspci -D`), `forward windows add
  tcp 2223 22`, `set windows network none`, then `install windows`: it makes a local `admin` with a
  generated password (`windows-password` in its machine folder), autologon, OpenSSH and the AMD driver
  alone, without AMD's software. SSH works with no network, so Windows is first online with telemetry off.
- Put the public key into `windows/firstboot.ps1` and run it, the first time with a key from
  `~/.ssh/id_*.pub`, which Guesthouse lets in, or the password:
  `ssh windows-vm 'powershell -NoProfile -ExecutionPolicy Bypass -Command -' < firstboot.ps1`. It adds
  the key, PowerShell as ssh's shell, permanent autologon, no sleep, lock screen or update restarts,
  volume 0, and no telemetry, error reports, ads, suggestions, Bing search, Copilot, Recall or promo
  apps. Then stop it, `set windows network nat` and start it, which also applies the search and Start
  settings.
- `vm.py`'s `run` and `sync` use MSYS2 in `C:\msys64`: take the newest dated `msys2-base-*.sfx.exe` of
  [msys2-installer](https://github.com/msys2/msys2-installer/releases), check its `.sig` against the
  key on [msys2.org](https://www.msys2.org/docs/installer/), copy it into the user's profile and run it
  with `-y -oC:\`. Its first-start steps don't run over ssh, so do
  `for step in /etc/post-install/*.post; do . "$step"; done` once, then `pacman -Syuu --noconfirm`
  twice (a core update ends the shell) and `pacman -S rsync`.
- `set windows allow-mcp on` lets `vm.py` take its screen and send input through Guesthouse's
  `ruxn-mcp`: QEMU's own display is not the GPU's, and Guesthouse keeps QMP to itself.
