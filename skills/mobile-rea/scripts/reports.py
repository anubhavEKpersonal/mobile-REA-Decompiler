"""A finding is a scoped answer, with local evidence bound at review time."""
import html
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from inventory import digest

ASSETS = Path(__file__).resolve().parents[1] / "assets"
STATES = ("verified", "partial", "blocked", "na")
LABELS = ("static", "device", "server", "document", "inference", "proposal")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value, replace=False):
    data = json.dumps(value, indent=2, ensure_ascii=True) + "\n"
    if replace:
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(path)
    else:
        with path.open("x", encoding="utf-8") as out:
            out.write(data)


def required(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or empty {name}")
    return value.strip()


def checklist(case, platforms):
    checks = {}
    for line in (case / "checks.tsv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        scope, name, question = line.split("\t")
        if scope not in ("android", "ios", "both") or not SLUG.fullmatch(name):
            raise ValueError(f"Invalid check {name!r}")
        for platform in platforms:
            if scope in ("both", platform):
                key = platform + "." + name
                if key in checks:
                    raise ValueError(f"Duplicate check {key}")
                checks[key] = required(question, "check question")
    if not checks:
        raise ValueError("Empty checklist")
    return checks


def validate(case, row, checks, seal=False, cache=None):
    if cache is None:
        cache = {}
    if not isinstance(row, dict):
        raise ValueError("Expected a finding object")
    key = required(row.get("check"), "check")
    if key not in checks or row.get("status") not in STATES:
        raise ValueError(f"Unknown check or status for {key}")
    if seal:
        row["question"] = checks[key]
    if row.get("question") != checks[key]:
        raise ValueError(f"{key} changed. Review this answer again.")
    required(row.get("summary"), "summary")
    if not isinstance(row.get("priority", False), bool):
        raise ValueError("priority must be a boolean")
    if row["status"] in ("partial", "blocked"):
        required(row.get("next"), "next step and access required")
    claims = row.get("claims", [])
    if not isinstance(claims, list):
        raise ValueError(f"{key} needs a list of claims")
    kinds = set()
    for claim in claims:
        if not isinstance(claim, dict) or claim.get("kind") not in LABELS:
            raise ValueError(f"Use a valid evidence kind for {key}")
        kinds.add(claim["kind"])
        required(claim.get("text"), "claim text")
        refs = claim.get("refs")
        if not isinstance(refs, list) or not refs:
            raise ValueError(f"Uncited claim in {key}")
        for ref in refs:
            rel = Path(required(ref.get("file"), "file"))
            target = (case / rel).resolve()
            if (rel.is_absolute() or not target.is_relative_to((case / "evidence").resolve())
                    or not target.is_relative_to(case.resolve()) or not target.is_file()
                    or target.stat().st_size == 0 or ".." in rel.parts or rel.parts[0] != "evidence"):
                raise ValueError(f"Use a non-empty local evidence file inside the case: {rel}")
            where = required(ref.get("at"), "line range, record, screen or address")
            if target not in cache:
                cache[target] = digest(target)
            if seal:
                ref["sha256"] = cache[target]
            if ref.get("sha256") != cache[target]:
                raise ValueError(f"Evidence changed for {key}: {rel}")
            if where.startswith("L") and re.match(r"L\d", where):
                match = re.fullmatch(r"L(\d+)(?:-L?(\d+))?", where)
                if not match:
                    raise ValueError("Use L12 or L12-L19 for line references")
                first = int(match[1])
                last = int(match[2] or first)
                if not 0 < first <= last:
                    raise ValueError("Invalid line interval")
                if (target, "lines") not in cache:
                    with target.open("rb") as stream:
                        cache[target, "lines"] = sum(1 for _ in stream)
                if last > cache[target, "lines"]:
                    raise ValueError(f"Line outside {rel}")
    if row["status"] in ("verified", "partial") and not kinds.intersection({"static", "device", "server", "document"}):
        raise ValueError(f"{key} needs direct evidence")
    if row["status"] == "verified":
        needed = {"backend": "server", "device": "device"}.get(key.split(".")[1])
        if needed and needed not in kinds:
            raise ValueError(f"{key} needs {needed} evidence")
    return key


def record(case, src, replace):
    data = load(src)
    key = validate(case, data, checklist(case, load(case / "case.json")["sources"]), seal=True)
    target = case / "findings" / (key + ".json")
    if target.exists() and not replace:
        raise ValueError(f"{key} already exists. Merge prior claims before --replace.")
    write(target, data, replace)
    print(key, data["status"])


def cell(value):
    return html.escape(str(value)).replace("|", "&#124;").replace("\n", " ")


def render(case, strict=False):
    meta = load(case / "case.json")
    checks = checklist(case, meta["sources"])
    rows, cache = {}, {}
    for p in sorted((case / "findings").glob("*.json")):
        row = load(p)
        key = validate(case, row, checks, cache=cache)
        if key != p.stem or key in rows:
            raise ValueError(f"Duplicate or misplaced finding {key}")
        rows[key] = row
    counts = Counter(rows[k]["status"] if k in rows else "open" for k in checks)
    stats = " · ".join(f"{counts[s]} {s}" for s in ("open", *STATES))
    out = ["# Mobile engineering report", "", f"Case **{cell(case.name)}** · {meta['created']}", "",
           stats, "", "Counts describe checklist answers. Tool runs, indexed files and recovered bodies are separate measures.",
           ""]
    highlighted = [k for k in checks if rows.get(k, {}).get("priority")]
    if not highlighted:
        highlighted = [k for k in checks if rows.get(k, {}).get("status") in ("verified", "partial")][:5]
    if highlighted:
        out += ["## Key answers", ""]
        for key in highlighted:
            row = rows[key]
            out += [f"**[{key}](#{key.replace('.', '-')}) · {row['status']}**  ", row['summary'], ""]
    out += ["## Build identity and scope", ""]
    for platform, info in meta["sources"].items():
        out += ["### " + ("iOS" if platform == "ios" else "Android"), ""]
        if "path" not in info:
            out += ["Installed app only. No package supplied.", ""]
            continue
        idx = case / "evidence" / (platform + ".jsonl")
        if digest(idx) != info["index_sha256"]:
            raise ValueError(f"Inventory changed for {platform}")
        out += [f"`{info['sha256']}` · {info['size']:,} bytes · [Member index](evidence/{idx.name})", "",
                ", ".join(f"{n:,} {k}" for k, n in sorted(info["counts"].items())), ""]
        protected = Counter(u["protection"] for u in info["units"] if "protection" in u)
        if protected:
            out += ["Mach-O load commands — " + ", ".join(f"{n} {k}" for k, n in protected.items()), ""]
    from ledger import rollup
    groups = {}
    for plat, kind, engine, uid, status in rollup(case, meta):
        groups.setdefault((plat, kind, engine), Counter())[status] += 1
    if groups:
        out += ["## Provider coverage", "", "Each count represents a unit. Ran means the process exited successfully. Read its limitations before drawing conclusions.", "",
                "| Platform | Kind | Engine | Unit states |", "|---|---|---|---|"]
        for (plat, kind, engine), group in sorted(groups.items()):
            tally = ", ".join(f"{v} {k}" for k, v in sorted(group.items()))
            out.append(f"| {plat} | {kind} | {engine} | {tally} |")
        out.append("")
    if rows:
        out += ["## Findings", ""]
    for key in highlighted + [k for k in checks if k in rows and k not in highlighted]:
        row = rows[key]
        out += [f'<a id="{key.replace(".", "-")}"></a>', f"### {key} · {row['status']}", "",
                checks[key], "", row["summary"], ""]
        for claim in row.get("claims", []):
            refs = []
            for r in claim["refs"]:
                url = quote(r['file'], safe="/")
                if re.fullmatch(r"L\d+(-L?\d+)?", r["at"]):
                    url += "#" + r["at"]
                refs.append(f"[{cell(r['at'])}]({url}) (`{r['sha256'][:12]}`)")
            out += [f"**{claim['kind']}**  " + claim["text"], "", "Evidence — " + ", ".join(refs), ""]
        if row.get("next"):
            out += ["**Next test**  " + row["next"], ""]
    out += ["## Coverage and outstanding work", "", "| Check | State | Question or next test |", "|---|---|---|"]
    for key, question in checks.items():
        row = rows.get(key, {})
        state = row.get("status", "open")
        anchor = f"[{key}](#{key.replace('.', '-')})" if row else key
        out.append(f"| {anchor} | {state} | {cell(row.get('next') or question)} |")
    out.append("")
    out.extend(["## Execution ledger", "", "A completed command still needs interpretation and review.", ""])
    for p in sorted((case / "evidence").glob("runs/*/run.json")):
        run = load(p)
        out.append(f"- [{cell(p.parent.name)}]({quote(p.relative_to(case).as_posix())}) — {cell(run['status'])}")
        if "listing_counts" in run:
            listing = ", ".join(f"{v:,} {k}" for k, v in run["listing_counts"].items())
            out.append(f"  - Recognized listing rows — {listing}")
        starts = p.parent / "inspect-macho-function-starts.json"
        if starts.is_file() and run["status"] == "finished":
            coverage = load(starts).get("normalized_result", {}).get("coverage", {})
            if "total_starts" in coverage:
                out.append(f"  - Mach-O function starts — {coverage['total_starts']:,} ({coverage['status']})")
        index = p.parent / "pseudo" / "decompile-index.json"
        if index.is_file():
            contents = load(index)
            if contents["target_sha256"] != run.get("target_sha256"):
                raise ValueError(f"Ghidra output belongs to another build: {index}")
            totals = Counter(f["status"] for f in contents["functions"])
            counts_text = ", ".join(f"{n} {k}" for k, n in totals.items())
            out.append(f"  - Ghidra function records — {counts_text or 'none'}. [Index]({quote(index.relative_to(case).as_posix())})")
    dest = case / "REPORT.md"
    if dest.is_symlink():
        raise ValueError("Refusing a linked report")
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(dest, stats)
    return 1 if strict and any(counts[s] for s in ("open", "partial", "blocked")) else 0
