"""Compute provider coverage and join sanitized event evidence without sending requests."""
import json
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone

from inventory import digest
from reports import load, write

ROUTES = {"asm": ("dex", "macho", "elf"), "rea": ("ipa", "splits", "apk", "macho", "elf", "bundle"),
          "jadx": ("apk", "dex"), "ghidra": ("macho", "elf"), "jni": ("apk",)}


def rollup(case, meta):
    by_unit = defaultdict(list)
    for path in sorted((case / "evidence" / "runs").glob("*/run.json")):
        data = load(path)
        if "unit" in data:
            by_unit[data["unit"]].append(data)
    for platform, source in meta["sources"].items():
        for unit in source["units"]:
            for engine, kinds in ROUTES.items():
                if unit["kind"] not in kinds:
                    continue
                if engine == "jadx" and unit["kind"] == "dex":
                    # Whole APK output is measured separately from a direct DEX pass.
                    continue
                runs = [r for r in by_unit[unit["id"]] if r["engine"] == engine
                        and r["input_sha256"] == unit["sha256"]]
                state = unit.get("protection", "clear")
                if state == "clear":
                    state = "untried"
                    if any(r["status"] == "finished" and r.get("limit") is None for r in runs):
                        state = "ran"
                    elif any(r["status"] == "finished" for r in runs):
                        state = "limited"
                    elif runs:
                        state = max(runs, key=lambda r: r["started"])["status"]
                yield (platform, unit["kind"], engine, unit["id"], state)


def batch(case, args, profile):
    from engines import analyze
    if args.kind not in ROUTES[args.engine] or (args.kind == "dex" and args.engine == "jadx"):
        raise ValueError("Unsupported batch. Use analyze for individual DEX files.")
    if args.max_units is not None and args.max_units < 1:
        raise ValueError("--max-units must be positive")
    queue, failures = [], []
    eligible = ("untried", "failed", "interrupted", "limited") if args.retry else ("untried",)
    for _, kind, engine, uid, status in rollup(case, load(case / "case.json")):
        if (kind, engine) == (args.kind, args.engine) and status in eligible:
            queue.append(uid)
    selected = queue[:args.max_units]
    print(f"{len(selected)} selected of {len(queue)} eligible", *selected)
    if not args.execute:
        print("Preview only. Inspect the units and disk budget before --execute.")
        return
    for args.unit in selected:
        try:
            analyze(case, profile, args)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            print(f"{args.unit} failed: {exc}")
            failures.append(args.unit)
    if failures:
        print("Failed units:", *failures)
        return 1


EVENTS = {"intent", "local-write", "queued", "send", "receive", "accepted", "rejected",
          "commit", "duplicate", "response", "retry", "refresh", "render", "job", "publish",
          "webhook-send", "webhook-receive", "webhook-ack", "push-send", "push-receive",
          "display", "action", "rollback", "cancel"}
SOURCES = {"android", "ios", "server", "worker", "storage", "provider", "receiver"}


def timeline(case, source, name):
    if not re.fullmatch(r"[a-z0-9-]{1,50}", name):
        raise ValueError("Use a short lowercase timeline name")
    grouped = defaultdict(list)
    with source.open(encoding="utf-8") as stream:
        for i, line in enumerate(stream, 1):
            event = json.loads(line)
            if (not isinstance(event, dict) or set(event) != {"at", "trace", "source", "event"}
                    or event["source"] not in SOURCES or event["event"] not in EVENTS
                    or not re.fullmatch(r"t[0-9]{1,8}", event["trace"])):
                raise ValueError(f"Invalid event or unexpected field at line {i}. Use anonymous trace aliases.")
            stamp = datetime.fromisoformat(event["at"].replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError("Include the clock offset in every event")
            grouped[event["trace"]].append(dict(event, line=i, at=stamp.astimezone(timezone.utc).isoformat()))
    if not grouped:
        raise ValueError("Empty timeline")
    traces = {}
    for trace, events in grouped.items():
        events.sort(key=lambda e: e["at"])
        counts = Counter(e["event"] for e in events)
        flags = []
        if counts["send"] > 1:
            flags.append("multiple sends")
        if counts["commit"] > 1:
            flags.append("multiple commit records, reconcile transaction identities")
        if counts["accepted"] and not counts["commit"]:
            flags.append("no commit record in sample")
        if counts["webhook-send"] and not counts["webhook-ack"]:
            flags.append("no webhook acknowledgement in sample")
        if counts["push-send"] and not counts["display"]:
            flags.append("no display record in sample")
        traces[trace] = dict(flags=flags, counts=dict(counts), events=events)
    output = case / "evidence" / ("timeline-" + name + ".json")
    write(output, dict(source_sha256=digest(source), traces=traces))
    print(output, len(traces), "traces. Timestamp order depends on clock alignment.")
