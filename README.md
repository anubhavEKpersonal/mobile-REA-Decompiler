# Mobile REA Decompiler

A portable investigation skill and Python toolkit for **any authorized Android or iOS app**. Start with an APK, a split APK archive, an IPA, an installed app or a combination. Trace what the app does, which code makes the decision, what the phone actually shows and which questions need owner-side evidence.

The deliverable is **one private `REPORT.md` per case**. It includes build identity, provider coverage, feature decisions, citations, device observations, unresolved questions and an execution ledger. An assistant or engineer interprets the evidence and writes the findings. The CLI handles repeatable collection, bookkeeping and verification.

[Start the skill](skills/mobile-rea/SKILL.md) · [Tool setup](skills/mobile-rea/references/setup.md) · [72 starting checks for a paired case](skills/mobile-rea/assets/checks.tsv) · [Phone testing](skills/mobile-rea/references/devices.md) · [Reporting](skills/mobile-rea/references/report.md)

## Give this to your assistant

Open the repository in Codex, Claude Code or any agent with local file access. Copy this prompt and replace the inputs. Omit what you do not have.

```text
Use the mobile-rea skill in skills/mobile-rea/SKILL.md. Read AGENTS.md.
App and scope: [app, build, questions, authorization and constraints]
Android: [absolute package path and/or installed package ID]
iOS: [absolute IPA path and/or installed bundle ID]
Private case: [new directory or existing case to resume]
Device profile: [trusted local path, approved phones and actions]
Owner evidence: [optional redacted logs, API schemas, source or test fixtures]

Discover the app's actual screens and business rules. Extend the checklist
for every distinct flow. Use REA, JADX and Ghidra where appropriate.
Use parallel specialists if available. Assign one controller per phone.
Trace trigger, eligibility, suppression, cooldown, actions, storage,
background work, client operation, failure and recovery. Check both
platforms independently. Drive the approved test journeys beyond launch
and save private checkpoints. Reconcile static, device and owner evidence.

Produce one REPORT.md with precise code references and negative controls.
Distinguish recovered code, reviewed behavior, observed execution and
owner-side proof. Include coverage counts, failed units and what would
resolve each open question. Keep all target material local. Resume the
same case for follow-ups. Do not publish findings or alter the target app.
```

### Where the skill lives

| Assistant | Entry point |
|---|---|
| Codex | [AGENTS.md](AGENTS.md), `.agents/skills/mobile-rea`, or explicitly request `$mobile-rea` |
| Claude Code | [CLAUDE.md](CLAUDE.md), `.claude/skills/mobile-rea`, or explicitly request `/mobile-rea` |
| Other local agents | Read [SKILL.md](skills/mobile-rea/SKILL.md) directly. Run `python3 skills/mobile-rea/scripts/audit.py --help`. |
| Assistant without local tools | Supply sanitized findings for interpretation. Run package and phone operations on a trusted local host. |

Both repository skill links point to the same self-contained [skill folder](skills/mobile-rea). Copy the **whole folder** to a client's skill directory if it does not follow symlinks. MCP is optional. REA and the decompilation engines are separate dependencies. No app-specific rules, binaries, identifiers or accounts ship here.

## Try it in a minute

Requires Python 3.9+ on macOS or Linux. This exercise uses synthetic events from a fictional app. It needs no phone, credentials, MCP or external package.

```sh
git clone https://github.com/anubhavEKpersonal/mobile-REA-Decompiler.git
cd mobile-REA-Decompiler
C=cases/first-run
A=skills/mobile-rea/assets
python3 mobile.py init "$C" --installed android
cp "$A/events.jsonl" "$C/evidence/sample.jsonl"
python3 mobile.py timeline "$C" "$C/evidence/sample.jsonl" --name sample
python3 mobile.py record "$C" "$A/finding.json"
python3 mobile.py journey "$C" android "$A/journey.json"
python3 mobile.py report "$C"
```

Open `cases/first-run/REPORT.md`. The example contains two sends, one recorded commit and an unconfirmed webhook delivery. A partial answer remains visible. Journey preview does not contact a phone.

## Investigate a build

```sh
python3 mobile.py doctor
C=cases/my-app-v1
python3 mobile.py init "$C" --android "/absolute/path/to/app.apks" --ios "/absolute/path/to/app.ipa"
python3 mobile.py units "$C" --kind apk
python3 mobile.py units "$C" --kind macho
python3 mobile.py checks "$C" --pending
```

Omit one input for a single platform. Android can be a standalone APK or a ZIP containing APKs, including extensionless archives. The IPA reader expects the standard `Payload/*.app` layout. Use `--installed ios` or `--installed android` for a phone-only case. Repeated `--installed` options work. Never reuse a case for different input bytes.

Choose IDs from the **current case**. The shell variables below stand for the specific APK and native image you chose. Select a readable thin image or add `--slice N` for a universal image.

```sh
python3 mobile.py analyze "$C" "$APK_ID"
python3 mobile.py analyze "$C" "$APK_ID" --engine jadx
python3 mobile.py analyze "$C" "$APK_ID" --engine jni
python3 mobile.py analyze "$C" "$IMAGE_ID"
python3 mobile.py analyze "$C" "$IMAGE_ID" --engine asm
python3 mobile.py analyze "$C" "$IMAGE_ID" --engine ghidra --limit 20
python3 mobile.py coverage "$C"
python3 mobile.py batch "$C" --kind elf --engine ghidra --max-units 2
```

The `asm` engine also accepts an individual DEX ID. It uses Android SDK `dexdump` for DEX and `llvm-objdump` for native images. Batch defaults to a preview. Add `--execute` to run untried units. Measure time and disk use before increasing the batch. `--retry` includes prior limited, failed and interrupted attempts. Use `--engine stage` on one supported member to get a private copy for focused analysis in REA. All paths containing spaces must be quoted.

## Check real phones

Create a private copy of [local.example.json](local.example.json) under `local/` and set the correct app and device for the new case. Remove any sample tool paths that do not apply. Use `--profile` **before** the subcommand. Follow the [physical-device guide](skills/mobile-rea/references/devices.md) to prepare the target and review the actions.

```sh
P=local/device.json
python3 mobile.py --profile "$P" doctor
python3 mobile.py journey "$C" android "$C/drafts/flow.json"
python3 mobile.py --profile "$P" journey "$C" android "$C/drafts/flow.json" --drive
python3 mobile.py --profile "$P" journey "$C" ios "$C/drafts/flow.json" --drive
```

Android uses REA over adb and Maestro. iOS uses a local Appium XCUITest session with an existing signed WebDriverAgent. The [shared flow format](skills/mobile-rea/assets/journey.json) supports platform-specific assertions, taps and checkpoint screenshots. Use project-native flows for richer actions. Match the installed build before attaching observations. The skill also covers optional Expo development clients.

## Decide when a case is done

| Review | Guide |
|---|---|
| APK splits, DEX, Kotlin, JNI, ELF, bundles, Swift, Objective-C, Mach-O, bridges and indirect calls | [Static investigation](skills/mobile-rea/references/static.md) |
| Screen graph, prompts, triggers, offline behavior, consent, time boundaries, rewards and failure tests | [Behavior matrix](skills/mobile-rea/references/behavior.md) |
| Client API models, incoming events, owner service code, worker and webhook reconciliation | [Contracts and traces](skills/mobile-rea/references/contracts.md) |
| Specialist assignments, evidence handoffs and independent verification | [Agent playbook](skills/mobile-rea/references/team.md) |
| Citations, status, review depth, uncertainty and implementation handoff | [Report format](skills/mobile-rea/references/report.md) |

Add app-specific questions to the case copy of `checks.tsv`. Store each answer as a draft based on [finding.json](skills/mobile-rea/assets/finding.json). Set `"priority": true` for the questions the user wants answered first. Record it, then regenerate the report.

```sh
python3 mobile.py record "$C" "$C/drafts/answer.json"
python3 mobile.py report "$C" --strict
```

Strict returns 1 when any check is open, blocked or partial. Validation errors return 2. Review provider coverage separately. A generated file, a recovered function, a reviewed function and a device-observed action represent different levels of knowledge.

**Limits.** An APK or IPA cannot supply private server code, current campaign settings or proof of webhook settlement. Those require authorized owner evidence. Protected or stripped binaries can leave code, names and dispatch paths unresolved. Use a matching readable build or symbols when available. No tool can guarantee every production path from one package.

**Privacy.** Use authorized inputs and test accounts. Keep cases, reports, extracts, logs, identifiers, images, credentials and signing material private. Ignore rules are a backstop. Check the staged files before any publication. Treat package contents as untrusted and isolate parsers.

**Verification.** Run `python3 -m unittest discover -s tests -v`. Tests use generated archives, a synthetic event ledger and simulated device adapters. A real-device pass needs separate evidence. See [REA](https://github.com/morluto/rea), [Ghidra](https://github.com/NationalSecurityAgency/ghidra) and [JADX](https://github.com/skylot/jadx) for their respective tools.
