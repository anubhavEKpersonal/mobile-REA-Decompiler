# Physical-device procedure

## Before driving

- Use an approved test account and the exact phone. Record model, OS, build, locale, timezone, role, network, battery/low-data mode, previous state, update delivery and experiment where visible. Avoid personal accounts and unrelated notifications. Keep any signing IDs, serials and raw captures private.
- Compare installed package ID, version, signing channel and feature availability with the indexed build. If different, record separate evidence tracks. A matching name alone cannot bind device results to a package hash.
- Use a private profile for each app/device pair. Copy [the profile template](../assets/local.example.json) into ignored `local/`, restrict file permissions, fill `android.serial` and `android.app` or `ios.udid` and `ios.app`. Leave irrelevant fields empty. Use the iPhone hardware UDID accepted by Xcode and Appium. Record the actual serial privately. Never auto-select the first listed device.
- Start with an installed, trusted build. For a requested installation use the approved distribution channel or your own signed test build. Confirm that replacing it will preserve intended test state. The journey command itself never installs the target. Device drivers may install their own helpers.
- One device owner at a time. Keep a cleanup log for settings and processes. Use a dedicated phone before changing network conditions. Do not erase data or reset permissions without authorization.

## Plan and run a journey

Adapt [the synthetic flow](../assets/journey.json) to actual identifiers. The format is a JSON array of single-key steps. Each `assert` verifies a visible element and saves a numbered screenshot. Each `tap` acts on a visible control. Strings can be shared or supplied per platform. Android uses a literal resource ID, iOS uses an accessibility ID. Use stable unique selectors. Begin and end with an assertion. Add an assertion after every meaningful transition, including errors and overlays. The helper intentionally omits text entry, purchases, system setting changes and arbitrary scripts.

```sh
python3 mobile.py journey "$C" android "$C/drafts/flow.json"
python3 mobile.py journey "$C" ios "$C/drafts/flow.json"
python3 mobile.py --profile "$P" journey "$C" android "$C/drafts/flow.json" --drive
python3 mobile.py --profile "$P" journey "$C" ios "$C/drafts/flow.json" --drive
```

The first two commands only preview. Review the real controls behind each selector and confirm scope before the last two. Keep test account entry in the project's trusted test harness. Use native flows or Appium for scrolling, gestures, dynamic waits and app-specific interactions beyond the common runner. Use screenshots and assertions there too. Do not accept "app launched" as journey completion.

## Android

1. Confirm USB debugging authorization, `rea list-adb-devices --json` and `adb -s "$SERIAL" get-state`. For any device operation always pin the selected serial, including with multiple phones or emulators. Resolve unauthorized or offline connections before proceeding.
2. Prefer REA tools `inspect_adb_package`, `start_adb_app`, `inspect_adb_window` and `capture_adb_screen`. For explicitly authorized installs use `install_adb_package` where supported or the approved complete split set for this device. A base-only replacement can cause misleading failures.
3. The runner uses the REA CLI to inspect, launch and read window focus, then executes generated Maestro YAML with `--device`, an explicit test output path and debug path. Review the initial and final focused window. For project flows run `maestro --device "$SERIAL" test --test-output-dir "$OUT" "$FLOW"`. Keep the capture directory under the case. Check [Maestro screenshot semantics](https://docs.maestro.dev/reference/commands-available/takescreenshot.md).
4. For a selected checkpoint capture a clean frame using `rea capture-adb-screen "$SERIAL" --output-directory "$OUT" --json`. For an authorized debug build, get exactly one current app PID from `adb -s "$SERIAL" shell pidof "$APP"`, then use `rea read-adb-logcat "$SERIAL" --pid "$PID" --count 100 --json` privately. Repeat PID selection after restart. Minimize, review and redact before creating shareable evidence. Skip broad device dumps.
5. For delivery/worker claims correlate scheduling, app lifecycle, visible UI, debug events and server evidence separately. A scheduled job record proves neither execution nor download completion.

## iPhone

Use Appium with XCUITest and a signed WebDriverAgent (WDA). This runner expects local Appium and an already running WDA forwarded to loopback. Keep both services local. Verify the mapping on each run, especially with two iPhones. A WDA URL already bound to a different phone cannot be corrected just by passing a UDID. See [XCUITest capabilities](https://appium.github.io/appium-xcuitest-driver/latest/reference/capabilities/) and [device preparation](https://appium.github.io/appium-xcuitest-driver/latest/preparation/real-device-config/).

1. Pair with Xcode, verify trust and Developer Mode as required, and identify the hardware with `xcrun devicectl list devices` plus Xcode Devices. Compare installed app metadata and choose the bundle ID. Use the WDA bundle ID only for WDA signing.
2. If missing, prepare a dedicated private tools directory, install an Appium version and compatible XCUITest driver selected for the host. Keep the same `APPIUM_HOME` for setup and use. A local project can use `npm install --save-exact appium` and `npx appium driver install xcuitest`. Record versions with `npx appium driver list --installed`. Locate the driver's WDA project and use Xcode to sign the runner with an eligible team. Do not commit signing material.
3. Run the signed WDA runner's tests on that UDID from Xcode, or use a locally configured project as below. Run the long-lived commands in separate terminals. The default ports are examples. Set `ios.wda_port` and `ios.appium_port` to match. Check the installed iproxy syntax for the loopback address and UDID. Confirm the server status, forwarding PID and target before driving.

```sh
xcodebuild -project "$WDA_PROJECT" -scheme WebDriverAgentRunner \
  -destination "platform=iOS,id=$UDID" -derivedDataPath "$WDA_DERIVED" \
  DEVELOPMENT_TEAM="$TEAM" CODE_SIGN_STYLE=Automatic test
iproxy -u "$UDID" 8100:8100
npx appium --address 127.0.0.1 --port 4723
curl --fail http://127.0.0.1:8100/status
curl --fail http://127.0.0.1:4723/status
```

4. The helper opens a W3C session with no reset, explicit bundle ID and UDID, and the existing WDA URL. It checks visibility, captures PNGs, timestamps steps and closes its own session even on an ordinary assertion failure. If the agent is untrusted or signing expired, use a valid authorized profile. If a local Maestro installation has verified real iPhone support for this toolchain, an equivalent flow is an optional fallback. Simulator observations stay separate.
5. Use the owner's Xcode console or sanitized debug events for authorized app logs. For push, universal links and sign-in, verify that the exact build and provisioning profile support the capability. A build without the required entitlements cannot validate that feature. Personal Team provisioning is time-limited. Check the actual profile before retesting. [Apple membership comparison](https://developer.apple.com/support/compare-memberships/).

## Optional owner-built Expo development client

This applies only to a project using a development client. For a store app skip this section. Read the project's own build and design criteria. Record the source commit and Metro revision, verify native dependencies and rebuild stale native shells. For Android use the project's Gradle debug task. For iOS use its Xcode workspace and scheme with the intended team. When the project explicitly supports a reduced-capability test target use its local entitlement override only for that build. Record the lost features. Do not change release entitlements or third-party packages.

- Run one Metro per project for both phones. Determine the current Mac LAN address on the correct interface. Use the project's API variable, an authorized reachable development service and its real ports. Verify both phones can reach Metro and the API. Do not reuse old IPs. For live reload avoid a CI-only Metro. Check the local Metro status and both bundle logs.
- From the mobile workspace run `npx expo start --dev-client --port "$METRO_PORT"` with the project's environment. Open the project's development client link with the percent-encoded Metro URL. For Android target `adb -s "$SERIAL" shell am start -a android.intent.action.VIEW -d "$LINK" "$APP"`. For iPhone use `xcrun devicectl device process launch -d "$UDID" --payload-url "$LINK" "$BUNDLE"` if available. Validate the app is running the intended project before the first action.
- Compare to a release-like signed build for cold offline launch. A phone disconnected from Metro can expose development tooling behavior. Record which assets were bundled, fetched or previously loaded.

## Final pass and cleanup

For each route test happy path, denial, interrupt, offline, retry, cancellation and return. Repeat in light and dark, large text and relevant locales. Record keyboard overlap, clipping, safe areas, labels, loading, disabled actions, visual hierarchy and focus. Compare against the owner's style guide only when supplied. Review the actual screenshots. If edits were requested on an owned project, fix and retest with a new build ID.

Record per platform, step, expected, observed, screenshot, time, build, network, outcome and next action. Keep blocked, skipped and failed separate. Restore initial device settings, stop only processes this task started, and retain raw material only in the agreed private location.
