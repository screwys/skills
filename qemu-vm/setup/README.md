# Building and repairing VMs

A VM in `config.toml` is a QEMU launcher that runs QEMU with `-qmp unix:qmp.sock,server=on,wait=off`
in its folder and passes extra arguments on, or a Guesthouse machine. It needs a disk with
`discard=unmap` (so space the guest frees leaves the image; macOS also needs `sudo trimforce
enable`), an ssh host with key login and passwordless admin rights, automatic login, and its output
volume at 0.

## macOS

- Install with [OSX-KVM](https://github.com/kholia/OSX-KVM) or
  [dockur/macos](https://github.com/dockur/macos). Then, from Recovery's Terminal (a root shell with
  the data volume under `/Volumes`): an `authorized_keys`, a `NOPASSWD` sudoers file and sshd enabled
  in `private/var/db/com.apple.xpc.launchd/disabled.plist`. Then turn on automatic login in Users &
  Groups.
- [reims-vgpu](https://github.com/steelbrain/reims-vgpu) gives the guest a Metal GPU on the host's
  Vulkan driver (macOS 26.4+, Linux 7.2+). `scripts/install-ctl.sh` builds its QEMU (in a toolbox on
  an immutable host). `reims-ctl create NAME --disk DISK --disk-mode in-place` adopts the disk, but
  its OpenCore image must present the disk's old Mac, or macOS reruns Setup Assistant: rebuild it with
  `reims-util opencore --show-picker --serial … --mlb … --uuid … --rom …` and the three
  `--add-kext PATH,20.0.0` of `~/.local/share/reims-ctl/prebuilt/kexts-*` (Graft, ReimsGraphics,
  RgfxGate). Then `reims-ctl set NAME --ssh-port PORT` forwards SSH; on a compositor without fifo-v1
  (niri) SDL opens the window through XWayland, whose keyboard grab the compositor ignores, so add
  `--env SDL_VIDEO_DRIVER=wayland` for a captured window to take its shortcuts. In `config.toml` the
  VM's `folder` is reims-ctl's VM directory, which holds `qmp.sock`, and `launch` is
  `["reims-ctl", "start", "NAME", "--headless"]`: each start puts the installed build's kexts into
  the OpenCore image, presenting the same Mac, so an update (`scripts/update-reims.py`) needs nothing
  more.
- Its virtio sound device comes up at full volume every boot: a LaunchAgent running
  `osascript -e 'set volume output volume 0 without output muted'` at login keeps it at 0.
- Repair: with the picker shown, any key stops its countdown. Send `key left` every 0.2 s through a
  reboot to hold it, then pick Recovery.

## Windows

[Guesthouse](https://guesthouse.ruxn.com) builds and runs it, with the host's AMD card shared over
Hyper-V GPU-PV. It is installed in the `guesthouse` distrobox (fedora-toolbox, from its signed RPM
repository) and run as `distrobox enter guesthouse -- guesthouse-vm …`.

- `guesthouse-vm new windows --iso WIN11.iso --kind windows --amd-card 0000:03:00.0 --amd-driver
  AMD-INSTALLER.exe --ssh on`, `forward windows add tcp 2223 22`, then `install windows`: it makes a
  local `admin` with a generated password (`windows-password` in its machine folder), autologon,
  OpenSSH and the AMD driver.
- Log in once with that password, put the public key into `windows/firstboot.ps1` and run it:
  `ssh windows-vm 'powershell -NoProfile -ExecutionPolicy Bypass -Command -' < firstboot.ps1`. It adds
  the key, PowerShell as ssh's shell, permanent autologon, no sleep, lock screen or update restarts,
  volume 0, and no telemetry, ads, suggestions, Bing search, Copilot, Recall or promo apps; restart
  once for the search and Start settings.
- `set windows allow-mcp on` lets `vm.py` take its screen and send input through Guesthouse's
  `ruxn-mcp`: QEMU's own display is not the GPU's, and Guesthouse keeps QMP to itself.
