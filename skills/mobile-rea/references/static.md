# Static investigation from package to behavior

## 1. Establish the denominator

1. Run `init` with absolute paths, then `units CASE`. Keep the source immutable. Each `evidence/{android,ios}.jsonl` line carries a member chain, SHA-256, uncompressed size and type. Index IDs apply only to that case. The archive itself has an empty chain. A ZIP of APKs is indexed one level deep. A copy of each selected member is staged under a generated filename. No archive path becomes an output path.
2. If given loose split APKs, retain originals and put copies in a fresh private ZIP with distinct names. Include all supplied splits, even those incompatible with the phone. Distinguish an inventory set from the subset installed. AABs need owner-supplied installable APKs for this path. Never infer a missing feature from one configuration split. Keep multiple releases in separate cases.
3. Review flags. The scanner rejects unsafe, duplicate, encrypted ZIP or symlink members and sets an aggregate expansion budget of 12 GiB and 300,000 entries. It reads up to 1 MiB of headers per member for classification. A parse gap needs a specialist pass. Raw DEX ID counts include references. They do not count implemented methods. An Info.plist can describe a resource bundle with no executable.
4. Record the tool version, exact input IDs, build, command, outputs, limitations, error states and analysis profile. `analyze CASE ID --engine stage` copies a single supported member into a private run for focused REA reads. With MCP, `open_binary` then `inspect_artifact` can produce an independent inventory. Page retained views and export needed evidence before closing your session. Keep the file hash with every address.
5. Compute denominators by platform, image, ABI and ownership. For a build comparison join by bundle ID, class descriptor, symbol or semantic function fingerprint. Never reuse raw addresses, obfuscated names or unit numbers across builds without matching evidence.

## 2. Android

| Layer | Procedure | Required output |
|---|---|---|
| Identity | `analyze CASE APK_ID`, REA `inspect_apk_signature` and `inspect_android_package`. Cross-check SDK `apksigner verify --verbose --print-certs` and `aapt2 dump badging` when available. | Package/version, min/target SDK, split name, signing digest and consistency, features, language/density/ABI and install disposition. A signature observation alone is no trust verdict. |
| Resources | Decode binary XML, resource table, locale variants, navigation graphs, themes, drawables, animation and raw configuration with `decode_android_resources` or apktool. | Resource key → numeric ID → UI usage → trigger. Separate bundled copy, fallback text, localized overrides and remote copy. |
| Components | Inventory application init, exported and internal entry points, providers, activities/aliases, receivers, services, launcher, app links, notification channels, TV/wear targets, startup libraries and WorkManager. | Entry point, lifecycle event, permission gate, declared versus actually registered, cancellation and destination. |
| Code | `analyze CASE APK_ID --engine jadx` on code-bearing packages. Cross-check problematic routines with `dexdump -d` on staged DEX or decoded smali. | Per DEX class definitions, implemented methods, abstract/native, synthetic, failed, reviewed, unresolved and reason. Never equate Java source-file count with DEX definitions. |
| Calls | REA `search_android_classes` → `inspect_android_class` → `inspect_android_method` with exact overload → `trace_android_references`. Inspect generated binding and DI factories. | Caller chain, original name/descriptor, DEX identity, decompiler lines, exact branch and bytecode offset for disputed facts. |
| JNI | `analyze CASE APK_ID --engine jni`. Compare app native declarations with `analyze CASE ELF_ID` exports for each ABI split. | Managed descriptor → library loader → export or registered table → address → return or callback. For split libraries match across package boundaries. Leave multiple candidates distinct. |

For Kotlin trace coroutine `invokeSuspend` labels, resume paths, cancellation and exception handlers. For Compose connect remembered state, view model, flow collection, navigation, recomposition and side effects. A lambda class name alone does not identify the triggering screen. Follow listeners through constructor captures, switch discriminators and event reducers. For Rx/Flow and background workers track subscription, execution context, deduplication, retry policy, persistence and termination. Verify time units before labeling a cooldown.

## 3. iOS

- Join `Payload/*.app/Info.plist`, nested bundle executables, frameworks, extensions, watch apps, widgets, privacy manifests and assets. For each record bundle ID, executable, architecture, UUID, min OS, app group, URL schemes, background modes and activation conditions. Confirm signing declarations with authorized bundle metadata. Distinguish advertised capabilities from profile allowances and user permissions.
- `units CASE --kind macho` reports thin image header status. Universal binaries require `analyze CASE ID --slice N` for each indexed slice. Record the slice hash, CPU, file offsets, preferred VM base, text ranges and encryption commands. For protected or unreadable code request the owner's readable build or symbols. Continue with allowed metadata and UI observations. A simulator build is separate evidence.
- `analyze CASE ID` reads function-start counts. To page starts use REA `inspect_macho_function_starts` with offset and limit. Cross-check LC_FUNCTION_STARTS, data-in-code, exports, unwind data, demangled symbols, string references and disassembly. Locate initialization and lifecycle calls, scene delegates, tasks, background completion handlers, extension callbacks and SwiftUI bodies.
- Use `inspect_native_dispatch_metadata`, `get_objc_classes`, `get_objc_protocols`, `analyze_swift_types` and `demangle_swift` where available. Resolve selectors with receiver provenance. Check superclass, category and dynamic override candidates. Resolve Swift protocol conformance, witness slot, thunk and concrete body. Inspect closure contexts, task continuation, enum payloads and fallback cases. Keep class method and instance method receivers distinct.
- For a widget, activity or extension find both producer and consumer. Track model creation, serialized fields, app-group writes, start/authorization, update, stale date, timeline refresh, dismissal, deep link and host state reconciliation. Check minimal, compact, expanded and lock-screen layouts separately. Separate an OS refresh request from actual rendering.
- For a resource-driven screen join localization keys, asset catalogs, storyboard/nib IDs, image variants and layout branches to actual field selection. Record conditional palette, theme, Dynamic Type and locale fallbacks. Confirm final composition on device.

## 4. Native work queue

Use `analyze CASE ID --engine asm` to save a numbered-by-address instruction listing for a DEX, ELF or readable Mach-O. Choose a specific slice for universal images. For example, `batch CASE --engine asm --kind dex --max-units 1` previews the first outstanding DEX. Use the private profile to specify `dexdump` from Android SDK Build Tools and `llvm-objdump` from LLVM, Xcode or the Android NDK. Review `instructions.txt` and its diagnostics. Counts are recognized text rows, sensitive to disassembler output format. Native labels are not a function inventory and DEX code rows do not include abstract or native declarations. Compare method descriptors and offsets with the higher-level output. Check disk use before expanding all instructions.

```sh
python3 mobile.py coverage "$C"
python3 mobile.py analyze "$C" "$IMAGE" --engine ghidra --limit 20
python3 mobile.py batch "$C" --kind macho --engine ghidra --max-units 2
```

A pilot is limited. A batch previews untried units, `--execute` performs the selection, and `--retry` includes prior failed, interrupted and limited attempts. Batches run sequentially and skip protected/unresolved images. Each invocation creates new output. For a large, partially written Ghidra journal, preserve the original, stage the identical input and use REA's own `decompile-all PATH --provider ghidra --output DIR --resume --json` on a working copy with identical hash, profile and layout. Never merge incompatible analyses.

For each image keep a function ledger with unit hash, architecture, original and normalized address, named/unnamed, provider, recovered ranges, external, thunk, failed reason, unresolved edges, review owner and referenced claim. Check the decompile index and journal against executable ranges independently. A clean run can omit functions. Count byte coverage only after unioning overlapping address ranges and excluding known data. Keep recovered, sampled, read, traced and device-observed denominators separate.

For a question start from a UI string, model, selector, notification category or side effect. Use `procedure_callers`, `procedure_callees`, `xrefs`, `read_function_instructions`, `resolve_native_call_targets` and `trace_native_values` as supported. Check branches, tail calls, stubs, relocation binds, computed tables, closures, callback registration and receiver lifetime. Match imports to implementations and back to callers. Validate decompiler simplifications with instructions, especially signed comparisons, flag masks, time constants, jump tables and truncated switch bodies. A nearby string or call does not prove a branch. When ambiguous retain competing targets and a discriminating test.

## 5. Mixed stacks and less obvious surfaces

| Signal | Next joins |
|---|---|
| React Native / Expo / Hermes | Embedded JS or bytecode version, Metro bundle vs release, owner-provided matching maps, native modules, event emitters, navigation, persisted JS state, update channel and actual running revision. |
| Flutter | Engine, Dart AOT snapshot and assets, plugin registrant, platform channels, callbacks and native views. Use REA Flutter readers when supported. Record unsupported snapshots. |
| Unity or .NET | Managed assemblies vs IL2CPP, metadata version, native registration, generated glue, scene or asset loading, delivery catalogs and callbacks into the host. |
| WebView or JS | Local page vs remote document, bridge registration and lifecycle, navigation, cache, message types and signed-in state. A downloaded web release may differ from embedded code. |
| Media, ML, maps, payments | Model files and variants, local vs hosted inference, hardware acceleration, codec loading, streaming, SDK callbacks, cancellation, permissions and fallback. |
| Dependency | Link manifest, SBOM, package metadata, license or symbol to an initialization site, real call and observable effect. Preserve evidence for exact versions or mark version unknown. |

Return to the visible behavior matrix. For each user-visible effect identify which layer owns it, which layers can suppress it and how to distinguish two implementations by observation.
