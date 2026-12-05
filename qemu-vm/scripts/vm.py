#!/usr/bin/env python3
"""Runs local QEMU VMs headless and drives their screen, keyboard and mouse over QMP.
Commands inside a VM go over SSH; this script is for its screen, power and files.

The VMs are in config.toml in this skill's folder:
  [vms.macos]
  folder = "~/VMs/macos"                    where QEMU makes qmp.sock (-qmp unix:qmp.sock,server=on,wait=off)
  launch = ["./macos.sh", "-display", "none"]   run in folder to boot it headless
  ssh = "macos-vm"                          the ssh host for ready, shutdown and your own commands
  ready = "stat -f %Su /dev/console"        run over ssh; the desktop is up once it prints ready_output
  ready_output = "admin"
  shutdown = "sudo shutdown -h now"         run over ssh by stop
  password = "…"                            the guest user's; or a command printing it, as an array
  shell = "zsh -l -s"                       a login shell running the script on its stdin, for run
  rsync = "/usr/local/bin/rsync"            the guest's rsync, for sync

vm.py VM start            boot it (or find it running); returns once ready_output appears
vm.py VM stop             shut it down; powers it off after 60 s if it hangs
vm.py VM shot FILE [--crop X,Y,WxH]   PNG of the screen or one rectangle, taken once it holds still
vm.py VM click X Y [--right] [--double]   screenshot pixels
vm.py VM key COMBO ...    QEMU key names joined by +: ret esc tab spc meta_l+q ctrl+alt+delete
vm.py VM type TEXT        types TEXT through the guest's keyboard layout (keys/VM.json, else US)
vm.py VM password         types its password into what has focus, without showing it
vm.py VM keymap probe     types every key plain, with shift, alt_r and shift+alt_r, each followed by
                          space and return, into what has focus: a terminal running `cat > FILE`,
                          say. Fetch FILE over ssh afterwards.
vm.py VM keymap learn FILE   turns that capture into keys/VM.json, which `type` then uses
vm.py VM sync DIR [PATH...]   mirrors git checkout DIR to ~/NAME (DIR's name): the files git lists,
                          plus the ignored PATHs given, with their file times, so builds stay
                          incremental; what git ignores in DIR, such as build output, stays there
vm.py VM run SCRIPT...    runs SCRIPT in the guest's shell; exits with its status
"""
import hashlib, json, os, pathlib, socket, struct, subprocess, sys, time, tomllib

SKILL = pathlib.Path(__file__).resolve().parent.parent
CONFIG = SKILL / "config.toml"
KEYMAPS = SKILL / "keys"
PROBE_KEYS = [*"abcdefghijklmnopqrstuvwxyz0123456789", "minus", "equal", "bracket_left", "bracket_right",
              "backslash", "semicolon", "apostrophe", "grave_accent", "comma", "dot", "slash", "less"]
PROBE_MODS = [[], ["shift"], ["alt_r"], ["shift", "alt_r"]]
US_SHIFTED = dict(zip("~!@#$%^&*()_+{}|:\"<>?", "`1234567890-=[]\\;',./"))
US_NAMES = {"`": "grave_accent", "-": "minus", "=": "equal", "[": "bracket_left", "]": "bracket_right",
            "\\": "backslash", ";": "semicolon", "'": "apostrophe", ",": "comma", ".": "dot", "/": "slash"}


def us_keys():
    keys = {" ": [["spc"]], "\n": [["ret"]], "\t": [["tab"]]}
    for c in map(chr, range(33, 127)):
        base = US_SHIFTED.get(c) or c.lower()
        name = US_NAMES.get(base, base)
        keys[c] = [(["shift"] if c in US_SHIFTED or c.isupper() else []) + [name]]
    return keys


def vm_settings(name):
    vms = tomllib.loads(CONFIG.read_text()).get("vms", {}) if CONFIG.exists() else {}
    if name not in vms:
        sys.exit(f"no [vms.{name}] in {CONFIG}; configured: {', '.join(vms) or 'none'} (vm.py --help)")
    vm = vms[name]
    vm["folder"] = pathlib.Path(vm["folder"]).expanduser()
    return vm


class QMP:
    def __init__(self, folder):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(60)  # QEMU serves one QMP client at a time; wait for the previous one
        try:
            self.s.connect(str(folder / "qmp.sock"))
        except (FileNotFoundError, ConnectionRefusedError):
            sys.exit(f"the VM in {folder} is not running (no QMP at qmp.sock); `start` boots it")
        self.f = self.s.makefile("rw")
        self.f.readline()
        self.cmd("qmp_capabilities")

    def cmd(self, name, **args):
        self.f.write(json.dumps({"execute": name, "arguments": args}) + "\n")
        self.f.flush()
        while True:
            reply = json.loads(self.f.readline())
            if "error" in reply:
                sys.exit(f"QMP {name}: {reply['error']['desc']}")
            if "return" in reply:
                return reply["return"]


def running(vm):
    probe = socket.socket(socket.AF_UNIX)
    probe.settimeout(5)
    try:
        probe.connect(str(vm["folder"] / "qmp.sock"))
        return True
    except (FileNotFoundError, ConnectionRefusedError):
        return False  # no socket, or a stale one nothing listens on
    except OSError:
        return True  # a busy QEMU whose listen queue is full is still running
    finally:
        probe.close()


def ssh(vm, command, timeout=15):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", vm["ssh"], command],
                          capture_output=True, text=True, timeout=timeout)


def wait(what, check, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if check():
                return
        except subprocess.TimeoutExpired:
            pass
        time.sleep(3)
    sys.exit(f"{what} did not happen within {seconds}s; look with `shot`")


def start(vm):
    if not running(vm):
        log = open(vm["folder"] / "qemu.log", "ab")
        subprocess.Popen(vm["launch"], cwd=vm["folder"], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         start_new_session=True)
        wait("QEMU start", lambda: running(vm), 30)
    wait("SSH", lambda: ssh(vm, "exit 0").returncode == 0, 600)
    wait("the desktop session", lambda: vm["ready_output"] in ssh(vm, vm["ready"]).stdout, 180)


def stop(vm):
    if not running(vm):
        return
    try:
        ssh(vm, vm["shutdown"])
    except subprocess.TimeoutExpired:
        pass
    deadline = time.time() + 60  # a shutdown right after boot can stall for minutes
    while running(vm) and time.time() < deadline:
        time.sleep(2)
    if running(vm):
        QMP(vm["folder"]).cmd("quit")


def screendump(q, path):
    q.cmd("screendump", filename=str(path), format="png")
    data = pathlib.Path(path).read_bytes()
    return data, struct.unpack(">II", data[16:24])


def shot(vm, path, crop=None):
    q = QMP(vm["folder"])
    path = pathlib.Path(path).resolve()
    last, still, deadline = None, 0, time.time() + 15
    while time.time() < deadline:
        data, _ = screendump(q, path)
        digest = hashlib.md5(data).digest()
        still = still + 1 if digest == last else 0
        last = digest
        if still >= 2:
            break
        time.sleep(0.7)
    if crop:
        x, y, size = crop.split(",")
        subprocess.run(["magick", str(path), "-crop", f"{size}+{x}+{y}", "+repage", str(path)], check=True)


def press(q, combo):
    def event(key, down):
        return {"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": key}}}
    q.cmd("input-send-event", events=[event(k, True) for k in combo])
    time.sleep(0.05)
    q.cmd("input-send-event", events=[event(k, False) for k in reversed(combo)])
    time.sleep(0.08)


def click(vm, x, y, right=False, double=False):
    q = QMP(vm["folder"])
    probe = vm["folder"] / ".size.png"
    _, (w, h) = screendump(q, probe)
    probe.unlink()
    q.cmd("input-send-event", events=[
        {"type": "abs", "data": {"axis": "x", "value": x * 32767 // (w - 1)}},
        {"type": "abs", "data": {"axis": "y", "value": y * 32767 // (h - 1)}}])
    time.sleep(0.1)
    for _ in range(2 if double else 1):
        for down in (True, False):
            q.cmd("input-send-event", events=[{"type": "btn", "data": {
                "down": down, "button": "right" if right else "left"}}])
            time.sleep(0.08)


def keymap(name):
    path = KEYMAPS / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else us_keys()


def learn(name, capture):
    """Each probe line is a key's output plus the space after it; no space means a dead key, which needs
    the space to print its accent alone."""
    lines = pathlib.Path(capture).read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    expected = len(PROBE_KEYS) * len(PROBE_MODS)
    if len(lines) < expected:
        sys.exit(f"{capture} has {len(lines)} lines, the probe types {expected}: was every key captured?")
    best = {}
    for i, key in enumerate(PROBE_KEYS):
        for j, mods in enumerate(PROBE_MODS):
            line = lines[i * len(PROBE_MODS) + j]
            if len(line) == 2 and line.endswith(" "):
                char, combos = line[0], [mods + [key]]
            elif len(line) == 1:
                char, combos = line, [mods + [key], ["spc"]]
            else:
                continue
            cost = (len(combos), len(mods))
            if char.strip() and (char not in best or cost < best[char][0]):
                best[char] = (cost, combos)
    table = {char: combos for char, (_, combos) in sorted(best.items())}
    table.update({" ": [["spc"]], "\n": [["ret"]], "\t": [["tab"]]})
    KEYMAPS.mkdir(exist_ok=True)
    (KEYMAPS / f"{name}.json").write_text(json.dumps(table, ensure_ascii=False, indent=0) + "\n")
    missing = [chr(c) for c in range(33, 127) if chr(c) not in table]
    print(f"{len(table)} characters; no key for {''.join(missing)!r}" if missing else f"{len(table)} characters")


def type_text(vm, name, text, secret=False):
    keys = keymap(name)
    missing = sorted({c for c in text if c not in keys})
    if missing:
        sys.exit(f"no key for {'a character of the password' if secret else repr(missing)} in {name}'s layout")
    q = QMP(vm["folder"])
    for c in text:
        for combo in keys[c]:
            press(q, combo)


def password(vm, name):
    value = vm.get("password")
    if value is None:
        sys.exit(f"no password in [vms.{name}] of {CONFIG} (vm.py --help)")
    if isinstance(value, str):
        return value
    run = subprocess.run(value, capture_output=True, text=True)
    if run.returncode:
        sys.exit(f"{value[0]} exited {run.returncode}: {run.stderr.strip()}")
    return run.stdout.removesuffix("\n")


def sync(vm, folder, extra):
    root = pathlib.Path(folder).resolve()
    git = lambda *args: subprocess.run(["git", "-C", root, *args, "-z"], capture_output=True, text=True,
                                       check=True).stdout.split("\0")
    files = [name for name in git("ls-files", "--cached", "--others", "--exclude-standard")
             if name and (root / name).is_file()]
    for path in extra:
        top = root / path
        walk = [(top.parent, [], [top.name])] if top.is_file() else os.walk(top)
        files += [str((pathlib.Path(d) / f).relative_to(root)) for d, _, names in walk for f in names]
    folders = {str(parent) for name in files for parent in pathlib.Path(name).parents} - {"."}
    escape = lambda name: "".join("\\" + c if c in "*?[\\" else c for c in name)
    # Protect rules keep what git ignores from deletion in the guest; the rest mirrors the list.
    rules = [f"P /{escape(name)}" for name in git("ls-files", "--others", "--ignored", "--exclude-standard",
                                                   "--directory") if name]
    rules += [f"+ /{escape(name)}/" for name in sorted(folders)] + [f"+ /{escape(name)}" for name in sorted(files)]
    rules.append("- *")
    run = subprocess.run(["rsync", "-rlpt", "--delete-excluded", "--filter=. -", "-e", "ssh",
                          f"--rsync-path={vm['rsync']}", f"{root}/", f"{vm['ssh']}:{root.name}/"],
                         input="\n".join(rules) + "\n", text=True)
    sys.exit(run.returncode)


def run_script(vm, script):
    sys.exit(subprocess.run(["ssh", vm["ssh"], vm["shell"]], input=script + "\n", text=True).returncode)


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    name, op, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    vm = vm_settings(name)
    if op == "start":
        start(vm)
    elif op == "stop":
        stop(vm)
    elif op == "shot":
        shot(vm, args[0], args[args.index("--crop") + 1] if "--crop" in args else None)
    elif op == "click":
        click(vm, int(args[0]), int(args[1]), "--right" in args, "--double" in args)
    elif op == "key":
        q = QMP(vm["folder"])
        for combo in args:
            press(q, combo.split("+"))
    elif op == "type":
        type_text(vm, name, " ".join(args))
    elif op == "password":
        type_text(vm, name, password(vm, name), secret=True)
    elif op == "keymap" and args[:1] == ["probe"]:
        q = QMP(vm["folder"])
        for key in PROBE_KEYS:
            for mods in PROBE_MODS:
                for combo in (mods + [key], ["spc"], ["ret"]):
                    press(q, combo)
    elif op == "keymap" and args[:1] == ["learn"] and len(args) == 2:
        learn(name, args[1])
    elif op == "sync" and args:
        sync(vm, args[0], args[1:])
    elif op == "run" and args:
        run_script(vm, " ".join(args))
    else:
        sys.exit(__doc__)


main()
