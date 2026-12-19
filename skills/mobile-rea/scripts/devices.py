"""Run a reviewed accessibility journey on one named phone. No device auto-selection."""
import base64
import http.client
import json
import os
import re
import time
from urllib.parse import quote

from engines import now, run, run_dir, tools
from reports import load, write, required

ELEMENT = "element-6066-11e4-a52e-4f735466cecf"


def plan(path, platform):
    data = load(path)
    if not isinstance(data, list) or not data or len(data) > 200:
        raise ValueError("Supply 1 to 200 journey steps")
    steps = []
    for n, step in enumerate(data, 1):
        if not isinstance(step, dict) or len(step) != 1 or next(iter(step)) not in ("assert", "tap"):
            raise ValueError(f"Invalid step {n}")
        op, value = next(iter(step.items()))
        if isinstance(value, dict):
            value = value.get(platform)
        value = required(value, f"selector for {platform} step {n}")
        if any(c in value for c in ("$", "\\", "\r", "\n", "\x00")):
            raise ValueError("Use literal accessibility labels or resource identifiers")
        steps.append((op, value))
    if steps[0][0] != "assert" or steps[-1][0] != "assert":
        raise ValueError("Begin and end with observable assertions")
    return steps


def maestro(app, steps):
    # Maestro id matching uses a regex. Quote literal identifiers.
    lines = ["appId: " + json.dumps(app), "---"]
    for n, (op, selector) in enumerate(steps, 1):
        literal = json.dumps("\\Q" + selector + "\\E")
        lines.extend(["- " + ("assertVisible" if op == "assert" else "tapOn") + ":",
                      "    id: " + literal])
        if op == "assert":
            lines.append(f"- takeScreenshot: step-{n:03d}")
    return "\n".join(lines) + "\n"


def android(out, cfg, steps, timeout, bins, env):
    serial = cfg["serial"]
    app = cfg["app"]
    for op in ("inspect-adb-package", "start-adb-app", "inspect-adb-window"):
        tail = [] if op == "inspect-adb-window" else [app]
        run([bins["rea"], op, serial, *tail, "--json"], out, env, op, timeout)
    flow = out / "flow.yaml"
    flow.write_text(maestro(app, steps), encoding="utf-8")
    driver_env = env.copy()
    if env.get("MOBILE_REA_MAESTRO_JAVA"):
        jdk = env["MOBILE_REA_MAESTRO_JAVA"]
        driver_env["JAVA_HOME"] = jdk
        driver_env["PATH"] = os.path.join(jdk, "bin") + os.pathsep + env["PATH"]
    run([bins["maestro"], "--device", serial, "test", "--test-output-dir", out / "maestro",
         "--debug-output", out / "debug", flow], out, driver_env, "maestro", timeout)
    run([bins["rea"], "inspect-adb-window", serial, "--json"], out, env, "final-window", timeout)
    for n, (op, _) in enumerate(steps, 1):
        if op == "assert" and not any(out.rglob(f"step-{n:03d}.png")):
            raise ValueError(f"Missing Android checkpoint {n}. Check Maestro output settings.")


def port(cfg, key, default):
    value = cfg.get(key, default)
    if type(value) is not int or not 0 < value <= 65535:
        raise ValueError(f"Invalid {key}")
    return value


def request(server_port, method, path, payload=None, timeout=30):
    conn = http.client.HTTPConnection("127.0.0.1", server_port, timeout=timeout)
    try:
        conn.request(method, path, body=None if payload is None else json.dumps(payload),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read(32 * 1024**2 + 1)
        if len(data) > 32 * 1024**2:
            raise ValueError("Appium response too large")
        value = json.loads(data)["value"]
        if response.status >= 300 or (isinstance(value, dict) and value.get("error")):
            if path.endswith("/element") and isinstance(value, dict) and value.get("error") == "no such element":
                return None
            raise ValueError(f"Appium command failed (HTTP {response.status}). Inspect private driver logs.")
        return value
    finally:
        conn.close()


def ios(out, cfg, steps, timeout):
    server = port(cfg, "appium_port", 4723)
    wda = port(cfg, "wda_port", 8100)
    caps = {"platformName": "iOS", "appium:automationName": "XCUITest", "appium:udid": cfg["udid"],
            "appium:bundleId": cfg["app"], "appium:noReset": True, "appium:shouldTerminateApp": False,
            "appium:webDriverAgentUrl": f"http://127.0.0.1:{wda}"}
    session = request(server, "POST", "/session", {"capabilities": {"alwaysMatch": caps}}, timeout)
    path = "/session/" + quote(session["sessionId"], safe="")
    try:
        returned = session.get("capabilities", {})
        if (returned.get("udid") or returned.get("appium:udid") or cfg["udid"]) != cfg["udid"]:
            raise ValueError("Appium reported another device")
        for n, (op, selector) in enumerate(steps, 1):
            deadline = time.monotonic() + min(20, timeout)
            while True:
                found = request(server, "POST", path + "/element",
                                {"using": "accessibility id", "value": selector})
                if found:
                    target = path + "/element/" + quote(found[ELEMENT], safe="")
                    if request(server, "GET", target + "/displayed"):
                        break
                if time.monotonic() >= deadline:
                    raise ValueError(f"iOS checkpoint {n} was not visible")
                time.sleep(0.4)
            if op == "tap":
                request(server, "POST", target + "/click", {})
            else:
                raw = base64.b64decode(request(server, "GET", path + "/screenshot"), validate=True)
                if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError("Invalid Appium screenshot")
                (out / f"step-{n:03d}.png").write_bytes(raw)
            with (out / "events.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(dict(step=n, op=op, at=now())) + "\n")
    finally:
        request(server, "DELETE", path)


def journey(case, profile, args):
    platform = args.platform
    if platform not in load(case / "case.json")["sources"]:
        raise ValueError("Platform outside the case")
    steps = plan(args.flow, platform)
    if not args.drive:
        print(json.dumps(steps, indent=2))
        print("Preview only. Review app, device and every action before --drive.")
        return
    cfg = profile.get(platform, {})
    target = required(cfg.get("serial" if platform == "android" else "udid"), "specific device identifier")
    app = required(cfg.get("app"), "app identifier")
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", target)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", app) or target.lower() in ("auto", "all")):
        raise ValueError("Choose exactly one explicit device and app")
    bins, env = tools(profile)
    if platform == "android" and not (bins["rea"] and bins["maestro"] and bins["adb"]):
        raise ValueError("Android needs REA, adb and Maestro")
    with run_dir(case, platform + "-journey", platform=platform, app=app) as (out, state):
        write(out / "steps.json", steps)
        if platform == "android":
            android(out, cfg, steps, args.timeout, bins, env)
        else:
            ios(out, cfg, steps, args.timeout)
        state["steps"] = len(steps)
