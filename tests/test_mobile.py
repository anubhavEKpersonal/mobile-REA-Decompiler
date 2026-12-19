"""Offline tests. All files and device responses below are synthetic."""
import base64
import io
import json
import plistlib
import struct
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "mobile-rea"
sys.path.insert(0, str(SKILL / "scripts"))

import audit
import devices
import engines
import inventory
import ledger
import reports


def archive(entries):
    sink = io.BytesIO()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED) as z:
        for key, value in entries.items():
            z.writestr(key, value)
    return sink.getvalue()


def image(crypt=0):
    return (struct.pack("<8I", 0xfeedfacf, 0x100000c, 0, 2, 1, 24, 0, 0)
            + struct.pack("<6I", 0x2c, 24, 0, 0, crypt, 0))


def ipa(binary):
    return archive({"Payload/Notes.app/Info.plist": plistlib.dumps(
        {"CFBundleIdentifier": "org.example.notes", "CFBundleExecutable": "Notes"},
        fmt=plistlib.FMT_BINARY), "Payload/Notes.app/Notes": binary})


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.case = self.root / "private case"
        self.ios = self.root / "test.ipa"
        self.ios.write_bytes(ipa(image()))
        self.android = self.root / "archive without extension"
        dex = bytearray(112)
        dex[:8] = b"dex\n035\0"
        dex[96:100] = struct.pack("<I", 2)
        self.base = archive({"AndroidManifest.xml": b"<manifest/>", "classes.dex": dex})
        self.split = archive({"AndroidManifest.xml": b"x", "lib/arm64-v8a/libnotes.so": b"\x7fELF\x02"})
        self.android.write_bytes(archive({"base.apk": self.base, "config.apk": self.split}))
        self.assets = SKILL / "assets"

    def cli(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            result = audit.dispatch(audit.parser().parse_args(list(map(str, args))))
        self.output = out.getvalue()
        return result or 0

    def start(self):
        self.cli("init", self.case, "--android", self.android, "--ios", self.ios)
        return reports.load(self.case / "case.json")["sources"]

    def test_intake_splits_and_binary_plist(self):
        sources = self.start()
        self.assertEqual(sources["android"]["counts"]["apk"], 2)
        self.assertEqual(sources["android"]["counts"]["elf"], 1)
        self.assertEqual(sources["ios"]["units"][1]["CFBundleIdentifier"], "org.example.notes")
        dex = next(u for u in sources["android"]["units"] if u["kind"] == "dex")
        self.assertEqual(dex["class_defs"], 2)
        self.assertEqual(sources["ios"]["units"][2]["protection"], "clear")
        self.assertTrue((self.case / ".gitignore").exists())
        with self.assertRaises(ValueError):
            self.start()

    def test_original_changed(self):
        self.start()
        self.android.write_bytes(self.base)
        with self.assertRaisesRegex(ValueError, "Input changed"):
            self.cli("analyze", self.case, "a00001", "--engine", "stage")

    def test_bad_member_and_truncated_zip(self):
        for data in [archive({"AndroidManifest.xml": b"x", "../leak": b"x"}), b"xyz"]:
            self.android.write_bytes(data)
            with self.assertRaises((ValueError, zipfile.BadZipFile)):
                self.start()
            self.assertFalse(self.case.exists())
            self.assertFalse((self.root / "leak").exists())

    def test_expansion_limit(self):
        with patch.object(inventory, "MAX_BYTES", 12), self.assertRaises(ValueError):
            self.start()

    def test_nested_extract_only_generated_target(self):
        source = self.start()["android"]
        unit = next(u for u in source["units"] if u["kind"] == "elf")
        self.cli("analyze", self.case, unit["id"], "--engine", "stage")
        output = next(self.case.glob("evidence/runs/*/input.so"))
        self.assertEqual(output.read_bytes(), b"\x7fELF\x02")
        self.assertEqual(inventory.digest(output), unit["sha256"])
        self.assertFalse(list(output.parent.glob("tmp*")))

    def test_encrypted_and_unreadable_never_analyzed(self):
        for i, binary in enumerate((image(1), image(0)[:-8])):
            self.case = self.root / str(i)
            self.ios.write_bytes(ipa(binary))
            self.start()
            with patch.object(engines, "run") as runner, self.assertRaisesRegex(ValueError, "Protected"):
                self.cli("analyze", self.case, "i00002", "--engine", "ghidra")
            runner.assert_not_called()

    def test_fat_slice_is_checked(self):
        blob = image(1)
        fat = struct.pack(">7I", 0xcafebabe, 1, 0x100000c, 0, 28, len(blob), 0) + blob
        self.ios.write_bytes(ipa(fat))
        self.start()
        with self.assertRaisesRegex(ValueError, "Choose --slice"):
            self.cli("analyze", self.case, "i00002", "--engine", "stage")
        with self.assertRaisesRegex(ValueError, "Protected"):
            self.cli("analyze", self.case, "i00002", "--engine", "stage", "--slice", 0)

    def test_batch_preview_and_retry(self):
        self.start()
        cmd = ["batch", self.case, "--kind", "apk", "--engine", "jadx", "--max-units", 1]
        self.cli(*cmd)
        self.assertIn("1 selected of 2", self.output)
        with patch.object(engines, "run", side_effect=ValueError("no tool")):
            self.assertEqual(self.cli(*cmd, "--execute"), 1)
        self.cli(*cmd)
        self.assertIn("1 selected of 1", self.output)
        with patch.object(engines, "run") as run:
            self.cli(*cmd, "--retry", "--execute")
            self.assertEqual(run.call_count, 1)
        self.cli("coverage", self.case)
        self.assertIn("a00001\tran", self.output)

    def test_instruction_listing_and_coverage(self):
        self.start()
        def fake(cmd, out, env, name, timeout):
            self.assertEqual(name, "instructions")
            (out / "instructions.txt").write_text(
                "Class #0     -\n      code          -\n00012e: 0e00      |0003: return-void\n")
        with patch.object(engines, "run", side_effect=fake):
            self.cli("batch", self.case, "--engine", "asm", "--kind", "dex", "--execute")
        self.cli("report", self.case)
        self.assertIn("1 bodies, 1 instructions", (self.case / "REPORT.md").read_text())
        self.cli("batch", self.case, "--engine", "asm", "--kind", "dex")
        self.assertIn("0 selected", self.output)

    def test_case_custom_question_and_priority(self):
        self.start()
        with (self.case / "checks.tsv").open("a") as f:
            f.write("both\tnote-edit\tWhat changes when editing?\n")
        draft = self.case / "drafts" / "note.json"
        reports.write(draft, dict(check="android.note-edit", priority=True, status="blocked",
                                  summary="No edit fixture.", next="Use a disposable note."))
        self.cli("record", self.case, draft)
        self.cli("report", self.case)
        text = (self.case / "REPORT.md").read_text()
        self.assertLess(text.index("No edit fixture."), text.index("## Build identity"))
        self.assertIn("ios.note-edit", text)
        self.assertTrue(text.index("## Findings") < text.index("## Coverage and outstanding work"))

    def test_installed_only_has_no_artifact_claims(self):
        self.cli("init", self.case, "--installed", "ios")
        self.assertIn("Installed app only", (self.case / "REPORT.md").read_text())
        self.assertEqual(self.cli("report", self.case, "--strict"), 1)
        self.cli("checks", self.case, "--pending")
        self.assertIn("ios.dispatch", self.output)
        self.assertNotIn("android.", self.output)

    def test_timeline_and_report_bound_to_evidence(self):
        self.start()
        src = self.case / "evidence" / "sample.jsonl"
        src.write_bytes((self.assets / "events.jsonl").read_bytes())
        self.cli("timeline", self.case, src, "--name", "sample")
        timeline = reports.load(self.case / "evidence" / "timeline-sample.json")
        self.assertIn("multiple sends", timeline["traces"]["t1"]["flags"])
        self.cli("record", self.case, self.assets / "finding.json")
        self.cli("report", self.case)
        result = (self.case / "REPORT.md").read_text()
        self.assertIn("1 partial", result)
        self.assertIn("evidence/sample.jsonl", result)
        with self.assertRaises(ValueError):
            self.cli("record", self.case, self.assets / "finding.json")
        src.write_text("different\n")
        with self.assertRaisesRegex(ValueError, "Evidence changed"):
            self.cli("report", self.case)

    def test_timeline_rejects_extra_fields(self):
        self.start()
        data = json.loads((self.assets / "events.jsonl").read_text().splitlines()[0])
        data["extra"] = "unexpected"
        p = self.root / "input"
        p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "unexpected field"):
            ledger.timeline(self.case, p, "test")

    def test_ref_integrity_and_evidence_type(self):
        self.start()
        data = {"check": "ios.backend", "summary": "Settlement", "status": "verified",
                "claims": [{"kind": "device", "text": "one effect", "refs": []}]}
        checks = reports.checklist(self.case, ["ios"])
        for path, at, err in [("../secret", "ref", "local evidence"), ("evidence/ios.jsonl", "L999", "Line outside"),
                              ("evidence/ios.jsonl", "L1", "server evidence")]:
            data["claims"][0]["refs"] = [{"file": path, "at": at}]
            with self.assertRaisesRegex(ValueError, err):
                reports.validate(self.case, data, checks, seal=True)

    def test_device_preview_and_single_device_rule(self):
        self.start()
        flow = self.assets / "journey.json"
        with patch.object(devices, "android") as controller:
            self.cli("journey", self.case, "android", flow)
            controller.assert_not_called()
        cfg = self.root / "bad.json"
        reports.write(cfg, {"android": {"serial": "a,b", "app": "org.example"}})
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.cli("--profile", cfg, "journey", self.case, "android", flow, "--drive")

    def test_android_selector_and_device(self):
        steps = devices.plan(self.assets / "journey.json", "android")
        flow = devices.maestro("org.example.notes", steps)
        self.assertIn("step-005", flow)
        self.assertNotIn("clearState", flow)
        self.assertIn("org.example.notes:id/editor", flow)
        def fake(cmd, out, *args):
            self.assertIn("abcd", cmd)
            if "--device" in cmd:
                for n in [1, 3, 5]:
                    (out / f"step-{n:03d}.png").write_bytes(b"image")
        with patch.object(devices, "run", side_effect=fake):
            devices.android(self.root, dict(serial="abcd", app="org.example.notes"),
                            steps, 12, dict(rea="rea", maestro="maestro"), {})

    def test_ios_assert_tap_screenshot_and_cleanup(self):
        calls = []
        def fake(port, method, path, payload=None, *args):
            calls.append((method, path))
            if path == "/session":
                self.assertEqual(payload["capabilities"]["alwaysMatch"]["appium:udid"], "device1")
                return {"sessionId": "test"}
            if path.endswith("/element"):
                return {devices.ELEMENT: "first"}
            if path.endswith("/displayed"):
                return True
            if path.endswith("/screenshot"):
                return base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()
        with patch.object(devices, "request", side_effect=fake):
            devices.ios(self.root, dict(udid="device1", app="org.example.notes"),
                        devices.plan(self.assets / "journey.json", "ios"), 12)
        self.assertEqual(len(list(self.root.glob("*.png"))), 3)
        self.assertEqual(calls.count(("POST", "/session/test/element/first/click")), 2)
        self.assertEqual(calls[-1], ("DELETE", "/session/test"))

    def test_ios_cleanup_on_failure(self):
        with patch.object(devices, "request", side_effect=[{"sessionId": "s"}, ValueError("driver"), None]) as call:
            with self.assertRaises(ValueError):
                devices.ios(self.root, dict(udid="a", app="org.example"), [("assert", "home")], 2)
            call.assert_called_with(4723, "DELETE", "/session/s")


if __name__ == "__main__":
    unittest.main()
