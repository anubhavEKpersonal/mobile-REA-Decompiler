#!/usr/bin/env python3
"""Mobile REA case driver. Python 3.9+ on macOS or Linux."""
import argparse
import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from devices import journey
from engines import analyze, doctor, now
from ledger import ROUTES, batch, rollup, timeline
from inventory import digest, scan
from reports import ASSETS, checklist, load, record, render, write


def init(args):
    if args.case.exists():
        raise ValueError("Choose a new case directory. Existing work will not be replaced.")
    sources = {}
    args.case.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.case.parent) as work:
        root = Path(work)
        (root / ".gitignore").write_text("*\n")
        for sub in ("evidence", "findings", "drafts"):
            (root / sub).mkdir()
        shutil.copyfile(ASSETS / "checks.tsv", root / "checks.tsv")
        for platform in ("android", "ios"):
            path = getattr(args, platform)
            if path:
                index = root / "evidence" / (platform + ".jsonl")
                with index.open("x", encoding="utf-8") as f:
                    info = scan(path.expanduser().resolve(strict=True), platform, f)
                info["index_sha256"] = digest(index)
                print(platform, info["counts"])
                sources[platform] = info
            elif platform in args.installed:
                sources[platform] = {"units": []}
        if not sources:
            raise ValueError("Provide --android PATH, --ios PATH or --installed PLATFORM")
        write(root / "case.json", dict(created=now(), sources=sources, schema=1))
        root.rename(args.case)
    # The report uses the final case name.
    render(args.case)


def units(case, kind):
    for platform, source in load(case / "case.json")["sources"].items():
        for unit in source["units"]:
            if not kind or kind == unit["kind"]:
                extra = {k: v for k, v in unit.items() if k not in ("id", "size", "kind", "members", "sha256")}
                print(unit["id"], unit["kind"], unit["size"], json.dumps(unit["members"]),
                      json.dumps(extra) if extra else "", sep="\t")


def checks(case, pending):
    for key, question in checklist(case, load(case / "case.json")["sources"]).items():
        path = case / "findings" / (key + ".json")
        state = load(path)["status"] if path.exists() else "open"
        if not pending or state not in ("verified", "na"):
            print(key, state, question, sep="\t")


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=Path, help="trusted private JSON profile, read only when named")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="show local tool discovery without contacting devices")
    for name, desc in [
            ("init", "index one or both packages, or start an installed-app case"),
            ("units", "list reviewable package members and image identifiers"),
            ("analyze", "run a local provider on one indexed unit"),
            ("batch", "preview or run outstanding units for one engine and file type"),
            ("coverage", "list provider work per indexed unit"),
            ("timeline", "join anonymous local client, server and webhook events"),
            ("journey", "preview or drive one reviewed device flow"),
            ("checks", "list the case checklist with review status"),
            ("record", "validate and bind a finding to evidence hashes"),
            ("report", "recheck evidence and generate one REPORT.md")]:
        q = sub.add_parser(name, help=desc)
        q.add_argument("case", type=Path)
        if name == "init":
            q.add_argument("--android", type=Path, help="APK or split archive (any extension)")
            q.add_argument("--ios", type=Path, help="IPA")
            q.add_argument("--installed", action="append", default=[], choices=("android", "ios"))
        if name == "units":
            q.add_argument("--kind")
        if name == "analyze":
            q.add_argument("unit")
            q.add_argument("--engine", choices=(*ROUTES, "stage"), default="rea")
            q.add_argument("--slice", type=int, help="zero-based universal slice")
            q.add_argument("--limit", type=int, help="Ghidra function limit, default all")
        if name == "batch":
            q.add_argument("--kind", required=True)
            q.add_argument("--engine", required=True, choices=tuple(ROUTES))
            q.add_argument("--max-units", type=int)
            q.add_argument("--retry", action="store_true", help="also select failed, interrupted and limited runs")
            q.add_argument("--execute", action="store_true")
            q.set_defaults(slice=None, limit=None)
        if name == "timeline":
            q.add_argument("events", type=Path)
            q.add_argument("--name", required=True)
        if name == "journey":
            q.add_argument("platform", choices=("android", "ios"))
            q.add_argument("flow", type=Path)
            q.add_argument("--drive", action="store_true", help="run the reviewed actions on the selected phone")
        if name in ("journey", "analyze", "batch"):
            q.add_argument("--timeout", type=int, default=120 if name == "journey" else 1800)
        if name == "checks":
            q.add_argument("--pending", action="store_true")
        if name == "record":
            q.add_argument("draft", type=Path)
            q.add_argument("--replace", action="store_true")
        if name == "report":
            q.add_argument("--strict", action="store_true", help="return 1 for open, partial or blocked checks")
    return p


def dispatch(args):
    profile = load(args.profile) if args.profile else {}
    if getattr(args, "timeout", 1) < 1:
        raise ValueError("Specify a positive timeout")
    if args.command == "doctor":
        return doctor(profile)
    args.case = args.case.expanduser().resolve()
    if args.command == "init":
        return init(args)
    case = args.case
    if load(case / "case.json").get("schema") != 1:
        raise ValueError("Unsupported case")
    if args.command == "units":
        return units(case, args.kind)
    if args.command == "analyze":
        return analyze(case, profile, args)
    if args.command == "batch":
        return batch(case, args, profile)
    if args.command == "timeline":
        return timeline(case, args.events, args.name)
    if args.command == "coverage":
        for item in rollup(case, load(case / "case.json")):
            print(*item, sep="\t")
        return
    if args.command == "journey":
        return journey(case, profile, args)
    if args.command == "checks":
        return checks(case, args.pending)
    if args.command == "record":
        return record(case, args.draft, args.replace)
    if args.command == "report":
        return render(case, args.strict)


def main():
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    os.umask(0o077)
    try:
        sys.exit(dispatch(parser().parse_args()) or 0)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError, struct.error,
            zipfile.BadZipFile, subprocess.SubprocessError) as e:
        print(f"mobile-rea: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
