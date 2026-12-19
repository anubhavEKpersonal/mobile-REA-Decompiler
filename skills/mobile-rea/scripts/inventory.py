"""Read local archives without executing or expanding their paths onto disk."""
import hashlib
import json
import plistlib
import stat
import struct
import tempfile
import zipfile
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path

MAX_BYTES = 12 * 1024**3  # cumulative decompressed, including inner APKs
MAX_FILES = 300000
MAX_HEADER = 1024**2
CHUNK = 256 * 1024
THIN = {b"\xcf\xfa\xed\xfe": ("<", 32), b"\xce\xfa\xed\xfe": ("<", 28),
        b"\xfe\xed\xfa\xcf": (">", 32), b"\xfe\xed\xfa\xce": (">", 28)}
FAT = {b"\xca\xfe\xba\xbe": (">", 20), b"\xca\xfe\xba\xbf": (">", 32),
       b"\xbe\xba\xfe\xca": ("<", 20), b"\xbf\xba\xfe\xca": ("<", 32)}


def digest(path):
    with path.open("rb") as stream:
        return consume(stream)[0]


def consume(stream, dest=None, limit=0):
    h = hashlib.sha256()
    prefix = bytearray()
    size = 0
    while True:
        chunk = stream.read(CHUNK)
        if not chunk:
            break
        size += len(chunk)
        h.update(chunk)
        if dest is not None:
            dest.write(chunk)
        if len(prefix) < limit:
            prefix.extend(chunk[:limit - len(prefix)])
    return h.hexdigest(), bytes(prefix), size


def macho(header, size):
    """Only clear a thin slice for analysis after walking its load commands."""
    if header[:4] in FAT:
        order, width = FAT[header[:4]]
        count, = struct.unpack_from(order + "I", header, 4)
        if not 0 < count <= 64:
            return {"protection": "unknown"}
        slices = []
        for i in range(count):
            cpu, subtype, start, length = struct.unpack_from(
                order + ("IIII" if width == 20 else "IIQQ"), header, 8 + i * width)
            if start + length > size or not length:
                return {"protection": "unknown"}
            slices.append(dict(cpu=cpu, subtype=subtype, offset=start, size=length))
        return {"protection": "check-slices", "slices": slices}
    order, offset = THIN[header[:4]]
    cpu, sub, _, count, length = struct.unpack_from(order + "IIIII", header, 4)
    end = offset + length
    info = {"cpu": cpu, "subtype": sub, "protection": "unknown"}
    if end > min(len(header), size) or not count or count > length // 8:
        return info
    crypt = []
    for _ in range(count):
        if offset + 8 > end:
            return info
        cmd, n = struct.unpack_from(order + "II", header, offset)
        if n < 8 or offset + n > end:
            return info
        if cmd in (0x21, 0x2C):
            if n < (24 if cmd == 0x2C else 20):
                return info
            crypt.append(struct.unpack_from(order + "I", header, offset + 16)[0])
        if cmd == 0x1B and n >= 24:
            info["uuid"] = header[offset + 8:offset + 24].hex()
        offset += n
    if offset == end:
        info.update(cryptids=crypt, protection="encrypted" if any(crypt) else "clear")
    return info


def classify(name, header, size, platform):
    lower = name.lower()
    if header.startswith(b"dex\n") and len(header) >= 112:
        return "dex", dict(method_ids=int.from_bytes(header[88:92], "little"),
                           class_defs=int.from_bytes(header[96:100], "little"))
    if header.startswith(b"\x7fELF"):
        return "elf", {"bits": {1: 32, 2: 64}.get(header[4] if len(header) > 4 else 0)}
    if header[:4] in THIN or (header[:4] in FAT and platform == "ios" and not lower.endswith(".class")):
        try:
            return "macho", macho(header, size)
        except struct.error:
            return "macho", {"protection": "unknown"}
    if lower.endswith("info.plist"):
        try:
            d = plistlib.loads(header)
            keys = ["CFBundleIdentifier", "CFBundleExecutable", "CFBundleVersion",
                    "CFBundleShortVersionString", "CFBundlePackageType", "MinimumOSVersion"]
            result = {k: d[k] for k in keys if isinstance(d.get(k), (str, int))}
            return "bundle", result
        except Exception:
            return "bundle", {"parse": "unreadable or exceeds header budget"}
    if lower.endswith("androidmanifest.xml"):
        return "manifest", {}
    if lower.endswith((".jsbundle", ".bundle.js", ".android.bundle", ".hbc", ".wasm",
                       ".dll", ".bc", ".mjs", ".js", ".dill", "global-metadata.dat")):
        return "runtime", {}
    if lower.endswith((".xcprivacy", ".car", ".storyboardc", ".arsc", ".strings", ".plist")):
        return "resource", {}
    return "other", {}


def checked_members(archive, budget):
    seen = set()
    items = archive.infolist()
    budget[0] += len(items)
    if budget[0] > MAX_FILES:
        raise ValueError("Archive member budget exceeded")
    for member in items:
        name = member.filename
        if (name in seen or member.orig_filename != name or "\\" in name
                or any(c in name for c in ("\r", "\n", "\t", "\0"))
                or any(p in ("..", ".", "") for p in name.rstrip("/").split("/"))
                or stat.S_ISLNK(member.external_attr >> 16) or member.flag_bits & 1):
            raise ValueError(f"Unsafe, duplicated or encrypted ZIP member {name!r}")
        seen.add(name)
        budget[1] += member.file_size
        if budget[1] > MAX_BYTES:
            raise ValueError("Expanded byte budget exceeded")
    return [i for i in items if not i.is_dir()]


def scan(path, platform, log):
    source = {"path": str(path), "sha256": digest(path), "size": path.stat().st_size}
    units, totals, budget = [], Counter(), [0, 0]

    def add(kind, chain, sha, size, facts):
        totals[kind] += 1
        row = dict(kind=kind, members=chain, sha256=sha, size=size, **facts)
        if kind not in ("resource", "other"):
            row["id"] = f"{platform[0]}{len(units):05d}"
            units.append(row)
        log.write(json.dumps(row, ensure_ascii=True) + "\n")

    def visit(file, parents, sha, size):
        with zipfile.ZipFile(file) as z:
            members = checked_members(z, budget)
            names = {i.filename for i in members}
            if platform == "ios":
                if not any(n.startswith("Payload/") and n.count("/") == 2 and
                           n.endswith(".app/Info.plist") for n in names):
                    raise ValueError("Expected an IPA with Payload/*.app/Info.plist")
                kind = "ipa"
            elif "AndroidManifest.xml" in names:
                kind = "apk"
            elif not parents and any(n.lower().endswith(".apk") for n in names):
                kind = "splits"
            else:
                raise ValueError("Expected an APK or ZIP containing APKs")
            add(kind, parents, sha, size, {})
            for entry in members:
                chain = parents + [entry.filename]
                nested = kind == "splits" and entry.filename.lower().endswith(".apk")
                with z.open(entry) as src, (tempfile.TemporaryFile() if nested else nullcontext()) as spool:
                    checksum, prefix, amount = consume(src, spool, MAX_HEADER)
                    if amount != entry.file_size:
                        raise ValueError("Incomplete ZIP member")
                    if nested:
                        spool.seek(0)
                        visit(spool, chain, checksum, amount)
                    else:
                        category, facts = classify(entry.filename, prefix, amount, platform)
                        add(category, chain, checksum, amount, facts)

    visit(path, [], source["sha256"], source["size"])
    if digest(path) != source["sha256"]:
        raise ValueError("Input changed during intake")
    source.update(counts=dict(totals), units=units, files=sum(totals.values()) - 1)
    return source


@contextmanager
def materialize(source, unit, tmp):
    """Stage only by generated ID. Never join a filename from the input to a host path."""
    current = Path(source["path"])
    if digest(current) != source["sha256"]:
        raise ValueError("Input changed. Create a new case for this build.")
    if not unit["members"]:
        yield current
        return
    for level, name in enumerate(unit["members"]):
        suffix = {"apk": ".apk", "elf": ".so", "dex": ".dex", "bundle": ".plist"}.get(unit["kind"], ".bin")
        dst = tmp / (str(level) + suffix)
        with zipfile.ZipFile(current) as z, z.open(name) as src, dst.open("xb") as out:
            sha, _, _ = consume(src, out)
        current = dst
    if sha != unit["sha256"]:
        raise ValueError("Member digest mismatch")
    yield current
