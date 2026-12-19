"""Explicit, bounded local tool runs. All outputs remain under the case."""
import os
import re
import shutil
import signal
import subprocess
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from inventory import MAX_HEADER, THIN, digest, macho, materialize
from reports import write, load


def now():
    return datetime.now(timezone.utc).isoformat()


def tools(profile):
    env = os.environ.copy()
    settings = profile.get("tools", {})
    for name, key in (("java_home", "JAVA_HOME"), ("ghidra", "GHIDRA_INSTALL_DIR"),
                      ("maestro_java_home", "MOBILE_REA_MAESTRO_JAVA"),
                      ("adb", "REA_ADB_PATH"), ("jadx_mcp_jar", "REA_JADX_MCP_JAR")):
        if settings.get(name):
            env[key] = str(Path(settings[name]).expanduser().resolve())
    for key in ("JAVA_HOME", "REA_ADB_PATH"):
        if env.get(key):
            p = Path(env[key])
            env["PATH"] = str(p / "bin" if key == "JAVA_HOME" else p.parent) + os.pathsep + env.get("PATH", "")
    bins = {}
    for name in ("rea", "java", "jadx", "adb", "maestro", "xcrun", "appium", "iproxy", "dexdump", "llvm-objdump"):
        val = settings.get(name) or (env.get("REA_ADB_PATH") if name == "adb" else None)
        bins[name] = shutil.which(os.path.expanduser(val or name), path=env["PATH"])
    return bins, env


def doctor(profile):
    bins, env = tools(profile)
    for name, path in bins.items():
        print(f"{name:12}", path or "not found")
    if bins["rea"]:
        print("REA release", subprocess.check_output([bins["rea"], "--version"], env=env,
                                                     timeout=20, text=True).strip())
    for key, filename in (("GHIDRA_INSTALL_DIR", "support/analyzeHeadless"),
                          ("JAVA_HOME", "bin/java"), ("REA_JADX_MCP_JAR", "")):
        if env.get(key):
            print(key, "present" if (Path(env[key]) / filename).is_file() else "check configured path")
        else:
            print(key, "check REA settings with rea config --get", key)
    print("Discovery only. Does not connect to a phone or validate provider execution.")


@contextmanager
def run_dir(case, title, **facts):
    root = case / "evidence" / "runs"
    root.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=title + "-", dir=root))
    print(out, flush=True)
    state = dict(started=now(), status="running", **facts)
    write(out / "run.json", state)
    try:
        yield out, state
    except BaseException as exc:
        state.update(status="interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                     error_type=type(exc).__name__)
        raise
    else:
        state.update(status="finished")
    finally:
        state["ended"] = now()
        write(out / "run.json", state, True)


def run(cmd, out, env, name, timeout):
    if not cmd[0]:
        raise ValueError(f"Missing tool for {name}. Check doctor and profile paths.")
    suffix = ".txt" if name in ("instructions", "maestro", "jadx") else ".json"
    with (out / (name + suffix)).open("xb") as stdout, (out / (name + ".stderr")).open("xb") as stderr:
        p = subprocess.Popen(cmd, cwd=out, env=env, stdout=stdout, stderr=stderr,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except BaseException:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            raise
    if code:
        if suffix == ".json":
            with (out / (name + suffix)).open("rb") as f:
                if b"cleanup_incomplete" in f.read(8192):
                    raise RuntimeError(f"Review provider cleanup before continuing. See {out}")
        raise ValueError(f"{name} exited {code}. Inspect the private output and stderr in {out}")


def instructions(bins, target, unit, out, env, timeout):
    is_dex = unit["kind"] == "dex"
    cmd = [bins["dexdump" if is_dex else "llvm-objdump"], "-d", target]
    run(cmd, out, env, "instructions", timeout)
    if is_dex:
        patterns = {"classes": rb"^Class #[0-9]+\s+-", "bodies": rb"^\s+code\s+-$",
                    "instructions": rb"^[0-9a-fA-F]+:.*\|[0-9a-fA-F]+:"}
    else:
        patterns = {"labels": rb"^[0-9a-fA-F]+ <.*>:$", "instructions": rb"^\s*[0-9a-fA-F]+:\s+"}
    compiled = {key: re.compile(rx) for key, rx in patterns.items()}
    counts = dict.fromkeys(compiled, 0)
    with (out / "instructions.txt").open("rb") as src:
        for line in src:
            for key, rx in compiled.items():
                if rx.match(line):
                    counts[key] += 1
    return counts


def select_slice(target, unit, index, tmp):
    if unit["kind"] != "macho":
        if index is not None:
            raise ValueError("--slice only applies to a universal Mach-O")
        return target
    protection = unit["protection"]
    if protection == "check-slices":
        if index is None or not 0 <= index < len(unit["slices"]):
            raise ValueError("Choose --slice with a zero-based index from units")
        info = unit["slices"][index]
        dst = tmp / "thin.bin"
        with target.open("rb") as src, dst.open("xb") as dest:
            src.seek(info["offset"])
            left = info["size"]
            while left:
                block = src.read(min(left, 256 * 1024))
                if not block:
                    raise ValueError("Truncated slice")
                left -= dest.write(block)
        with dst.open("rb") as f:
            head = f.read(MAX_HEADER)
        if head[:4] not in THIN:
            raise ValueError("Unexpected slice header")
        parsed = macho(head, info["size"])
        if parsed.get("cpu") != info["cpu"] or parsed.get("subtype") != info["subtype"]:
            raise ValueError("Slice mismatch")
        protection, target = parsed["protection"], dst
    elif index is not None:
        raise ValueError("Thin image has no slice index")
    if protection != "clear":
        raise ValueError("Protected or unreadable image. Use an owner-provided readable build and matching symbols.")
    return target


def analyze(case, profile, args):
    meta = load(case / "case.json")
    matches = [(s, u) for s in meta["sources"].values() for u in s["units"] if u["id"] == args.unit]
    if len(matches) != 1:
        raise ValueError("Choose one indexed unit ID from units")
    source, unit = matches[0]
    kind, engine = unit["kind"], args.engine
    routes = {"ipa": ["inspect-artifact"], "splits": ["inspect-artifact"],
              "apk": ["inspect-apk-signature", "inspect-android-package"],
              "macho": ["inspect-macho-function-starts"], "elf": ["inspect-native-exports"],
              "bundle": ["inspect-plist"]}
    eligible = {"asm": ("dex", "macho", "elf"), "rea": routes, "jadx": ("apk", "dex"), "ghidra": ("macho", "elf"),
                "jni": ("apk",), "stage": ("apk", "dex", "macho", "elf", "runtime", "bundle")}
    if kind not in eligible[engine]:
        raise ValueError(f"{engine} does not handle {kind}. Use a parent package or a specialist reader.")
    if args.limit is not None and (engine != "ghidra" or args.limit < 1):
        raise ValueError("Use a positive --limit with ghidra")
    bins, env = tools(profile)
    with run_dir(case, args.unit + "-" + engine, unit=unit["id"], engine=engine,
                 input_sha256=unit["sha256"], slice=args.slice, limit=args.limit) as (out, state):
        with tempfile.TemporaryDirectory(dir=out) as directory:
            tmp = Path(directory)
            with materialize(source, unit, tmp) as raw:
                target = select_slice(raw, unit, args.slice, tmp)
                state["target_sha256"] = digest(target)
                if state["target_sha256"] != unit["sha256"] and args.slice is None:
                    raise ValueError("Unit digest mismatch")
                if engine == "asm":
                    state["listing_counts"] = instructions(bins, target, unit, out, env, args.timeout)
                    if not state["listing_counts"]["instructions"]:
                        raise ValueError("No instruction rows recognized. Review the private listing.")
                    return
                if engine == "stage":
                    dst = out / ("input" + {"apk": ".apk", "dex": ".dex", "elf": ".so",
                                           "bundle": ".plist"}.get(kind, ".bin"))
                    shutil.copyfile(target, dst)
                    if digest(dst) != state["target_sha256"]:
                        raise ValueError("Staged digest mismatch")
                    return
                if engine == "jadx":
                    run([bins["jadx"], "-d", out / "decoded", target], out, env, "jadx", args.timeout)
                    return
                if engine == "ghidra":
                    cmd = [bins["rea"], "decompile-all", target, "--provider", "ghidra",
                           "--output", out / "pseudo", "--json"]
                    if args.limit:
                        cmd += ["--limit", str(args.limit)]
                    run(cmd, out, env, "ghidra", args.timeout)
                    return
                ops = ["inspect-android-jni-bindings"] if engine == "jni" else routes[kind]
                failures = []
                for op in ops:
                    cmd = [bins["rea"], op, target, "--json"]
                    if op == "inspect-macho-function-starts":
                        cmd += ["--limit", "0"]
                    elif op != "inspect-plist":
                        cmd += ["--detail", "summary", "--evidence_output", out / (op + ".bundle.json")]
                    try:
                        run(cmd, out, env, op, args.timeout)
                    except ValueError as exc:
                        failures.append(str(exc))
                if failures:
                    raise ValueError("\n".join(failures))
