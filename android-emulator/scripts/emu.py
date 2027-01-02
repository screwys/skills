#!/usr/bin/env python3
"""Runs the Android emulator headless and drives the project's app on it.
One emulator for every session and project. Any command boots it when it is down, and it shuts itself
down after 15 idle minutes, so there is nothing to stop and nobody stops it under another session.
It only ever talks to the emulator, never to a phone.
`emu.py --device NAME COMMAND` drives a second kind of device (a TV, a tablet) the project names:
its own emulator next to the first, booted and shut down the same way.

The project's settings are in android-emulator.toml, in its main checkout's root or a folder right
below it (an ignored .local/, say):
  avd = "Pixel35"            the AVD to boot (default: the only one there is)
  package = "org.example.app"   the app that open and log mean
  install = ["./gradlew", "installDebug"]   builds and installs it, run in the current checkout
  emulator_args = ["-writable-system"]   extra emulator flags for that AVD (here or under a device)
  [devices.tv]
  avd = "Tv36"               the AVD that --device tv boots

emu.py start            boot it (or find it running); returns once Android is up
emu.py install          run the project's install command, then open the app
emu.py open             bring the app to the front, starting it if needed
emu.py shot FILE [--crop X,Y,WxH]   PNG of the screen or of one rectangle, taken once
                        it holds still: no sleep needed before it
emu.py tree [TEXT]      what is on screen, one line each: class 'text' x,y flags; TEXT filters
emu.py tap TEXT | X Y [--long]   tap the element with that text or description, or a point
emu.py swipe X1 Y1 X2 Y2 [MS]    MS defaults to 300
emu.py type TEXT        emu.py key BACK ENTER ...   (Android key names)
emu.py log [N]          the app's last logcat lines, or the crash buffer when it is not running
emu.py adb ARGS...      any other adb command on the emulator: shell, push, reverse, uninstall ...
emu.py headunit [LINE]  Android Auto's desktop head unit against the emulator's Android Auto, with no
                        window: starts it when it is not running, then sends LINE to its console:
                        `tap X Y`, `keycode back`, `night`; `screenshot FILE` waits for the PNG, `help`
                        lists the rest. It stops with the emulator
The host's loopback is 10.0.2.2 inside the emulator. Its app data is disposable but kept between checks.
"""
import argparse, fcntl, os, pathlib, re, shlex, subprocess, sys, time, tomllib
import xml.etree.ElementTree as ElementTree

SDK = pathlib.Path(os.environ.get("ANDROID_HOME") or pathlib.Path.home() / "Android/Sdk")
PORT = 5556
SERIAL = f"emulator-{PORT}"
# Outside the checkouts, so every project and session workspace sees the same emulator state.
STATE = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "emu"
USED = STATE / "used"
IDLE = 15 * 60
DEVICE = None
GEARHEAD = "com.google.android.projection.gearhead"


def main_checkout():
    """The main checkout, so session workspaces share its settings; None outside a project."""
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
    return pathlib.Path(common).parent if common else None


def config_file():
    """android-emulator.toml in the main checkout's root or a folder right below it; None when absent."""
    main = main_checkout()
    if not main:
        return None
    found = [path for path in [main / "android-emulator.toml", *sorted(main.glob("*/android-emulator.toml"))]
             if path.is_file()]
    if len(found) > 1:
        sys.exit("several android-emulator.toml files: " + ", ".join(map(str, found)))
    return found[0] if found else None


def project():
    """The project's settings; empty outside a project or without the file."""
    path = config_file()
    return tomllib.loads(path.read_text()) if path else {}


def setting(name):
    value = project().get(name)
    if not value:
        sys.exit(f"`{name}` is not set in this project's android-emulator.toml ({config_file() or 'none found'})")
    return value


def select(name):
    """Points every command at a device from the project's [devices] table: its own port and state."""
    global DEVICE, PORT, SERIAL, STATE, USED
    names = sorted(project().get("devices", {}))
    if name not in names:
        sys.exit(f"no [devices.{name}] in this project's android-emulator.toml ({config_file() or 'none found'})")
    DEVICE, PORT = name, PORT + 2 + 2 * names.index(name)
    SERIAL, STATE = f"emulator-{PORT}", STATE / name
    USED = STATE / "used"


def avd():
    if DEVICE:
        return project()["devices"][DEVICE].get("avd") or sys.exit(f"[devices.{DEVICE}] names no `avd`")
    if name := project().get("avd"):
        return name
    names = subprocess.run([str(SDK / "emulator/emulator"), "-list-avds"], capture_output=True,
                           text=True).stdout.split()
    if len(names) != 1:
        sys.exit(f"{len(names)} AVDs ({', '.join(names)}); name one as `avd` in android-emulator.toml")
    return names[0]


def adb(*args, check=True, binary=False, timeout=120):
    result = subprocess.run([str(SDK / "platform-tools/adb"), "-s", SERIAL, *args],
                            capture_output=True, timeout=timeout)
    if check and result.returncode:
        sys.exit(f"adb {' '.join(args)}: {(result.stderr or result.stdout).decode(errors='replace').strip()}")
    return result.stdout if binary else result.stdout.decode(errors="replace").replace("\r", "")


def booted():
    state = subprocess.run([str(SDK / "platform-tools/adb"), "-s", SERIAL, "shell", "getprop", "sys.boot_completed"],
                           capture_output=True, text=True)
    return state.stdout.strip() == "1"


def touch():
    """Marks the emulator as in use, and says so when another session was just using it."""
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")[:8]
    if USED.exists():
        other, age = USED.read_text(), time.time() - USED.stat().st_mtime
        if other and other != session and age < 300:
            print(f"note: session {other} used the emulator {int(age)}s ago; it has one app and one screen",
                  file=sys.stderr)
    USED.write_text(session)


def start():
    touch()
    # Two sessions starting at once share one boot.
    with open(STATE / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if booted():
            return
        # Its host GPU mode needs an X display even with no window, and agents run without one, so
        # the emulator alone gets the desktop's.
        desktop = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True).stdout
        display = dict(line.split("=", 1) for line in desktop.splitlines() if "=" in line).get("DISPLAY")
        if not display:
            sys.exit("the desktop session has no DISPLAY for the emulator's GPU")
        # Host GPU mode saves snapshots it cannot load back (goldfish_address_space), and the cold boot
        # that follows a failed load dies, so every boot is cold and nothing is saved.
        process = subprocess.Popen([str(SDK / "emulator/emulator"), "-avd", avd(), "-port", str(PORT),
                                    "-no-window", "-no-audio", "-no-snapshot",
                                    *(project()["devices"][DEVICE] if DEVICE else project()).get("emulator_args", [])],
                                   env=os.environ | {"DISPLAY": display},
                                   stdin=subprocess.DEVNULL, stdout=open(STATE / "emulator.log", "w"),
                                   stderr=subprocess.STDOUT, start_new_session=True)
        end = time.time() + 240
        while not booted():
            if process.poll() is not None or time.time() > end:
                process.kill()
                tail = (STATE / "emulator.log").read_text(errors="replace").splitlines()
                errors = [line for line in tail if "ERROR" in line or "FATAL" in line]
                sys.exit("the emulator did not boot:\n" + "\n".join((errors or tail)[-12:]))
            time.sleep(2)
        subprocess.Popen([sys.executable, "-I", __file__, *(["--device", DEVICE] if DEVICE else []), "_watch"],
                         stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def watch():
    """Shuts the emulator down once no command has used it for a while."""
    while booted():
        if time.time() - USED.stat().st_mtime > IDLE:
            adb("emu", "kill", check=False)
            break
        time.sleep(30)
    if pid := headunit_pid():
        os.kill(pid, 15)


def headunit_pid():
    try:
        pid = int((STATE / "headunit.pid").read_text())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def headunit():
    """The head unit server is Android Auto's unexported service, so a root shell starts it."""
    if headunit_pid():
        return
    if GEARHEAD not in adb("shell", "pm", "list", "packages", GEARHEAD):
        sys.exit(f"{GEARHEAD} is not installed on {SERIAL}")
    adb("root")
    adb("wait-for-device")
    adb("shell", "am", "start-foreground-service", "-n", f"{GEARHEAD}/.companion.DeveloperHeadUnitNetworkService")
    # adb accepts the head unit's connection before the service listens, then drops it.
    end = time.time() + 30
    while ":5277 " not in adb("shell", "ss", "-ltn"):
        if time.time() > end:
            sys.exit("Android Auto's head unit service did not start listening")
        time.sleep(0.5)
    adb("forward", "tcp:5277", "tcp:5277")
    home = SDK / "extras/google/auto"
    libcxx = sorted(SDK.glob("ndk/*/toolchains/llvm/prebuilt/linux-x86_64/lib/x86_64-unknown-linux-gnu"))
    if not (home / "desktop-head-unit").exists() or not libcxx:
        sys.exit("the head unit needs the SDK's extras/google/auto and an NDK for its libc++")
    console = STATE / "headunit.in"
    if not console.exists():
        os.mkfifo(console, 0o600)
    log = STATE / "headunit.log"
    # SDL's dummy driver draws into memory: no window on the desktop, and screenshot still works.
    env = {key: value for key, value in os.environ.items() if key not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env |= {"SDL_VIDEODRIVER": "dummy", "SDL_RENDER_DRIVER": "software", "LD_LIBRARY_PATH": str(libcxx[-1])}
    # Its sound and microphone use ALSA's default device, which is the desktop's PipeWire. ALSA reads
    # $XDG_CONFIG_HOME/alsa/asoundrc after the system's configuration, so its null device wins there:
    # it plays nothing and records silence. The head unit itself reads only XDG_DATA_HOME.
    silent = STATE / "headunit-config"
    (silent / "alsa").mkdir(parents=True, exist_ok=True)
    (silent / "alsa/asoundrc").write_text("pcm.!default { type null }\n")
    env["XDG_CONFIG_HOME"] = str(silent)
    # Opened read-write, so the head unit never reads an end of input, which it takes as quit.
    process = subprocess.Popen([str(home / "desktop-head-unit")], cwd=home, env=env,
                               stdin=os.open(console, os.O_RDWR), stdout=open(log, "w"),
                               stderr=subprocess.STDOUT, start_new_session=True)
    (STATE / "headunit.pid").write_text(str(process.pid))
    end = time.time() + 30
    while "Verify returned: ok" not in log.read_text(errors="replace"):
        if process.poll() is not None or time.time() > end:
            process.kill()
            tail = [line for line in log.read_text(errors="replace").splitlines() if not line.startswith("ALSA")]
            sys.exit("the head unit did not connect:\n" + "\n".join(tail[-12:]))
        time.sleep(0.5)


def headunit_send(line):
    log = STATE / "headunit.log"
    seen = len(log.read_text(errors="replace"))
    words = line.split()
    if words[:1] == ["screenshot"] and len(words) == 2:
        file = pathlib.Path(words[1]).resolve()
        file.unlink(missing_ok=True)
        # Until Android Auto has drawn its first frame the head unit has nothing to save.
        end = time.time() + 30
        while not file.exists():
            if time.time() > end:
                sys.exit(f"the head unit saved no screenshot; see {log}")
            with open(STATE / "headunit.in", "w") as console:
                console.write(f"screenshot {file}\n")
            time.sleep(2)
        print(file)
        return
    with open(STATE / "headunit.in", "w") as console:
        console.write(line + "\n")
    time.sleep(1)
    print(log.read_text(errors="replace")[seen:].rstrip())


def open_app(name):
    adb("shell", "monkey", "-p", name, "-c", "android.intent.category.LAUNCHER", "1")
    end = time.time() + 20
    while time.time() < end:
        if name + "/" in adb("shell", "dumpsys", "activity", "activities", "|", "grep", "topResumedActivity", check=False):
            return
        time.sleep(0.5)
    sys.exit(f"{name} did not come to the front; see emu.py log")


def install():
    log = STATE / "install.log"
    with open(log, "w") as output:
        code = subprocess.run(setting("install"), stdout=output, stderr=subprocess.STDOUT,
                              env=os.environ | {"ANDROID_SERIAL": SERIAL}).returncode
    lines = log.read_text(errors="replace").splitlines()
    if code:
        errors = [line for line in lines if re.match(r"e: |error|FAILURE|\* What went wrong", line)]
        sys.exit("\n".join((errors or lines)[-25:]) + f"\ninstall failed; full log {log}")
    name = setting("package")
    adb("shell", "am", "force-stop", name)
    open_app(name)
    print(f"installed and opened {name}")


def shot(file, crop):
    """Waits for two equal frames, so nobody has to guess a sleep; gives up on a moving screen."""
    end, last = time.time() + 4, None
    # An Automotive image has a second display (the cluster); screencap wants the main one named.
    main_display = re.search(r"Display (\d+) \(HWC display 0\)", adb("shell", "dumpsys", "SurfaceFlinger", "--display-id"))[1]
    while True:
        frame = adb("exec-out", "screencap", "-d", main_display, "-p", binary=True)
        if frame == last or time.time() > end:
            break
        last = frame
        time.sleep(0.3)
    pathlib.Path(file).write_bytes(frame)
    if crop:
        from PIL import Image
        x, y, width, height = (int(part) for part in crop.replace("x", ",").split(","))
        Image.open(file).crop((x, y, x + width, y + height)).save(file)
    print(pathlib.Path(file).resolve())


def elements():
    """(class, text, x, y, flags) of everything on screen that has text or takes input."""
    for _ in range(4):
        dump = adb("exec-out", "uiautomator", "dump", "/dev/tty", check=False)
        if "<hierarchy" in dump:
            break
        time.sleep(0.7)
    else:
        sys.exit("the screen never went idle for a dump (an animation is running); use emu.py shot")
    found = []

    def label(node):
        return node.get("text") or node.get("content-desc") or ""

    def walk(node, named):
        text = label(node)
        flags = [flag for flag in ("clickable", "long-clickable", "checkable", "checked", "selected", "scrollable",
                                   "focused") if node.get(flag) == "true"]
        if node.get("enabled") == "false":
            flags.append("disabled")
        if not text and "clickable" in flags:
            # A Compose button is an unnamed box around its text or icon: it takes that name.
            text = next((label(child) for child in node.iter("node") if label(child)), "")
            named = text
        elif text and text == named:
            return
        left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
        if (text or flags) and right > left and bottom > top:
            found.append((node.get("class").rsplit(".", 1)[-1], text, (left + right) // 2, (top + bottom) // 2,
                          " ".join(flags)))
        for child in node:
            walk(child, named)

    for top in ElementTree.fromstring(dump[dump.index("<hierarchy"):dump.rindex(">") + 1]):
        walk(top, None)
    return found


def find(text):
    named = [element for element in elements() if element[1]]
    matches = ([element for element in named if element[1].lower() == text.lower()]
               or [element for element in named if text.lower() in element[1].lower()])
    # A label and the clickable row around it share a centre often enough; one tap serves both.
    points = sorted({(x, y) for _, _, x, y, _ in matches})
    if len(points) != 1:
        listing = "\n".join(f"  {kind} {name!r} {x},{y} {flags}" for kind, name, x, y, flags in matches)
        sys.exit(f"{len(points)} places match {text!r}; tap one by its x y:\n{listing}" if matches
                 else f"nothing on screen matches {text!r}; emu.py tree lists what is there")
    return points[0]


def main():
    if sys.argv[1:2] == ["--device"] and len(sys.argv) > 2:
        select(sys.argv.pop(2))
        del sys.argv[1]
    if sys.argv[1:2] == ["_watch"]:
        return watch()
    if sys.argv[1:2] == ["adb"]:
        start()
        return subprocess.run([str(SDK / "platform-tools/adb"), "-s", SERIAL, *sys.argv[2:]]).returncode
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("start", "install", "open", "adb"):
        commands.add_parser(name)
    capture = commands.add_parser("shot")
    capture.add_argument("file")
    capture.add_argument("--crop", help="X,Y,WxH: save only that rectangle")
    commands.add_parser("tree").add_argument("text", nargs="?", default="")
    tap = commands.add_parser("tap")
    tap.add_argument("target", nargs="+")
    tap.add_argument("--long", action="store_true")
    swipe = commands.add_parser("swipe")
    swipe.add_argument("path", type=int, nargs=4)
    swipe.add_argument("ms", type=int, nargs="?", default=300)
    commands.add_parser("type").add_argument("text")
    commands.add_parser("key").add_argument("keys", nargs="+")
    commands.add_parser("log").add_argument("lines", type=int, nargs="?", default=60)
    commands.add_parser("headunit").add_argument("line", nargs="*")
    args = parser.parse_args()
    start()
    if args.command == "start":
        print(f"running as {SERIAL}")
    elif args.command == "install":
        install()
    elif args.command == "open":
        open_app(setting("package"))
    elif args.command == "shot":
        shot(args.file, args.crop)
    elif args.command == "tree":
        for kind, name, x, y, flags in elements():
            if args.text.lower() in name.lower():
                print(f"{kind} {name!r} {x},{y} {flags}".rstrip())
    elif args.command == "tap":
        numbers = [part for part in args.target if re.fullmatch(r"\d+(\.\d+)?", part)]
        x, y = map(float, numbers) if len(numbers) == len(args.target) == 2 else find(" ".join(args.target))
        point = [str(int(x)), str(int(y))]
        adb("shell", "input", *(["swipe", *point, *point, "700"] if args.long else ["tap", *point]))
        print(f"tapped {point[0]},{point[1]}")
    elif args.command == "swipe":
        adb("shell", "input", "swipe", *map(str, args.path), str(args.ms))
    elif args.command == "type":
        adb("shell", "input", "text", shlex.quote(args.text.replace(" ", "%s")))
    elif args.command == "key":
        for key in args.keys:
            adb("shell", "input", "keyevent", key if key.startswith("KEYCODE_") else f"KEYCODE_{key.upper()}")
    elif args.command == "log":
        pid = adb("shell", "pidof", setting("package"), check=False).strip()
        print(adb("logcat", "-d", "-t", str(args.lines), *(["--pid", pid] if pid else ["-b", "crash"])).rstrip())
    elif args.command == "headunit":
        headunit()
        if args.line:
            headunit_send(" ".join(args.line))


if __name__ == "__main__":
    sys.exit(main())
