# Workstation and tool selection

The core uses the Python 3.9+ standard library. Use a trusted macOS or Linux host. Xcode device workflows require a Mac. The toolkit never installs a provider, signs a build, selects a target or starts a paid service on startup. Use a project-specific, ignored profile. In code examples `C` is a private case path, and `P` is a trusted profile path.

## Engines

| Job | Required for this path | Verify |
|---|---|---|
| Index, report, timeline | Python only | `python3 mobile.py --help` |
| REA CLI or agent tools | [REA](https://github.com/morluto/rea) and a supported Node runtime | `rea --version` and the selected command's `--help` |
| APK component and focused method reads | REA and a compatible JADX headless provider | `rea doctor --provider jadx` |
| Whole Java-like output | [JADX CLI](https://github.com/skylot/jadx) and compatible JDK | `jadx --version` |
| ELF / Mach-O pseudocode | [Ghidra](https://github.com/NationalSecurityAgency/ghidra) and supported JDK | `rea doctor --provider ghidra` |
| Bytecode fallback | Android SDK Build Tools, optional apktool | Check installed `dexdump`, `aapt2`, `apksigner` and `apktool` help |
| Android UI | SDK platform-tools, REA, [Maestro](https://docs.maestro.dev/) | `rea inspect-adb-client` and `maestro test --help` |
| iPhone UI | Xcode, paired phone, signed WebDriverAgent, Appium XCUITest, local USB forwarding | `xcrun devicectl list devices` and Appium's installed driver list |

This CLI targets REA 7.0.0. On this reference setup Ghidra 12.2 uses JDK 25. Other versions should follow their own release requirements. Prefer existing installations. A minimal **optional** local REA installation in a trusted tools directory, separate from the case, is:

```sh
npm view rea-agents@7.0.0 engines
npm install --prefix "$HOME/.local/mobile-rea-tools" rea-agents@7.0.0
export PATH="$HOME/.local/mobile-rea-tools/node_modules/.bin:$PATH"
rea --version
```

Use the provider's installation package, verify its published integrity and inspect its requirements. Configure paths for this shell using `JAVA_HOME`, `GHIDRA_INSTALL_DIR`, `REA_JADX_MCP_JAR` and `REA_ADB_PATH` as needed. REA's JADX headless JAR and the standalone `jadx` executable have different purposes. Set only tools needed for the job. Do not globally change the JDK for a project that uses another build JDK.

```sh
rea config --get GHIDRA_INSTALL_DIR
rea config --get JAVA_HOME
rea config --get REA_JADX_MCP_JAR
python3 mobile.py --profile "$P" doctor
```

The profile's `tools` object accepts `rea`, `adb`, `jadx`, `maestro`, `dexdump`, `llvm-objdump`, `java_home`, `ghidra` and `jadx_mcp_jar`. Each points to the executable, directory or JAR named. Delete unset example paths to use PATH. An external profile may select executables. Only use one you control. A profile passed to this CLI affects its own children, never an existing MCP server. If Maestro requires a different JDK, set `tools.maestro_java_home`. Keep accounts and secrets outside profiles.

## Agent integration

The skill and REA server are separate. Read the advertised MCP schemas. With an existing connected REA provider, proceed directly. If the host lacks MCP, use CLI commands. Where manual stdio configuration is supported, use the absolute trusted `rea` launcher and `["--mcp"]` arguments. Make the Node executable visible to GUI clients too. An example configuration follows.

```json
{"mcpServers":{"rea":{"command":"/absolute/path/to/rea","args":["--mcp"]}}}
```

Alternatively inspect `rea setup --dry-run --client codex` or `rea setup --dry-run --client claude` and review the setup plan before making any changes. Keep plugin-managed servers under the same installation owner. Avoid registering a second copy. If a tool name differs, use `rea --help`, `rea COMMAND --help` and the live MCP schemas.

## Operating constraints

Use a new private volume or directory with enough space for archives, temporary files, decoded output and analysis databases. Measure a pilot split and a representative large image before a batch. Limit concurrent memory-heavy jobs. Disable cloud sync for private evidence. Use isolated, patched tools when parsing unknown files. The inventory's limits are resource checks, not a security sandbox.

For missing providers record the failed operation, provider version, diagnostics and retry criterion. For a deadline check whether the provider still owns the job before retrying. Resolve retained cleanup owners first. Do not repeatedly open new sessions against an unknown running job. Save and close only your own sessions.
