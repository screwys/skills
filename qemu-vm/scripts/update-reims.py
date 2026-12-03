#!/usr/bin/env python3
"""Updates reims-vgpu with reims-ctl update: pulls the checkout reims-ctl was installed from and
builds and installs it again, or says it is current. A running VM keeps the build it started with.

On a host without the build's packages (an immutable one), it runs in a toolbox that has them,
named in config.toml in this skill's folder:
  [reims]
  toolbox = "reims"

update-reims.py [ARG ...]   ARGs go on to reims-ctl update (--channel development)"""
import pathlib, shutil, subprocess, sys, tomllib

if {"-h", "--help"} & set(sys.argv[1:]):
    sys.exit(print(__doc__))
config = pathlib.Path(__file__).resolve().parent.parent / "config.toml"
toolbox = tomllib.loads(config.read_text()).get("reims", {}).get("toolbox") if config.exists() else None
update = [shutil.which("reims-ctl") or sys.exit("reims-ctl is not installed"), "update", *sys.argv[1:]]
if toolbox:
    # Inside a toolbox the host checks would read and change the container; reims-ctl doctor checks the host.
    update = ["toolbox", "run", "-c", toolbox, "env", "REIMS_INSTALL_SKIP_HOST_CHECKS=1", *update]
sys.exit(subprocess.run(update).returncode)
