#!/usr/bin/env python3
"""Updates reims-vgpu: pulls the checkout reims-ctl was installed from and builds and installs it
again with its scripts/install-ctl.sh --update. A running VM keeps the build it started with.

On a host without the build's packages (an immutable one), it builds in a toolbox that has them,
named in config.toml in this skill's folder:
  [reims]
  toolbox = "reims"

update-reims.py [ARG ...]   ARGs go on to install-ctl.sh (--yes, --skip-qemu)"""
import os, pathlib, subprocess, sys, tomllib

if {"-h", "--help"} & set(sys.argv[1:]):
    sys.exit(print(__doc__))
data = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share")
repo = tomllib.loads((data / "reims-ctl/install.toml").read_text())["repo"]
config = pathlib.Path(__file__).resolve().parent.parent / "config.toml"
toolbox = tomllib.loads(config.read_text()).get("reims", {}).get("toolbox") if config.exists() else None

# The build writes metal2vulkan's git source into Cargo.lock, a change the pull refuses to overwrite.
subprocess.run(["git", "-C", repo, "checkout", "--", "Cargo.lock"], check=True)
install = ["scripts/install-ctl.sh", "--update", *sys.argv[1:]]
if toolbox:
    # Inside a toolbox the host checks would read and change the container; reims-ctl doctor checks the host.
    install = ["toolbox", "run", "-c", toolbox, "env", "REIMS_INSTALL_SKIP_HOST_CHECKS=1", *install]
sys.exit(subprocess.run(install, cwd=repo).returncode)
