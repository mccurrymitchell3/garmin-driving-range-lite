# Garmin Driving Range Lite

![Garmin Driving Range Lite at the driving range](img/Driving_Range_Hero_Image.png)

Garmin Driving Range Lite is a free, simple Garmin Connect IQ watch app for
basic driving range practice. It records a golf FIT activity, counts swings, and
shows a short recap after the activity is saved.

This repository is intended to be public so other Connect IQ developers can see
the project structure, app lifecycle, FIT recording, custom FIT fields, and
simple sensor-based swing counting.

## Features

- Starts a golf FIT activity when the app opens.
- Tracks elapsed time, heart rate, swing count, and Garmin activity calories.
- Detects swings from high-frequency accelerometer samples using the fastest
  rate supported by the device, capped at 100 Hz, with a short warmup period
  after start/resume to avoid startup sensor noise.
- Lets the user adjust swings manually with `Up` and `Down`.
- Uses `Start`/`Enter`/`Menu` to pause, resume, save, or discard.
- Adds a cumulative swing-count chart and final swing total to the synced
  activity in Garmin Connect.
- Shows a single-screen saved-activity recap for swings, duration, and calories.

## Controls

- `Start`, `Enter`, or `Menu`: open the pause menu.
- `Up`: add one swing.
- `Down`: subtract one swing, stopping at zero.
- Summary screen select/back/menu: exit the app.

Screen taps, holds, releases, swipes, and the back button are consumed during
the activity so the session is not accidentally interrupted.

## Preview

<p align="center">
  <img src="img/Activity_Watch_Face.png" alt="Driving Range Lite activity screen on a Garmin watch" width="262">
  &nbsp;&nbsp;
  <img src="img/Garmin_Driving_Range_Watch_Display.png" alt="Driving Range Lite running during a range session" width="265">
</p>

<p align="center">
  <img src="img/Driving_Range_Cover_Image.png" alt="Driving Range Lite Connect IQ store artwork" width="380">
</p>

### Garmin Connect

Saved activities include the final swing count in the Connect IQ stats section
and a chart showing how the count changed during the session.

<p align="center">
  <img src="img/Garmin_Connect_Activity_Stats.png" alt="Final swing count in Garmin Connect activity stats" width="300">
  &nbsp;&nbsp;
  <img src="img/Garmin_Connect_Activity_Charts.png" alt="Cumulative swing-count chart in Garmin Connect" width="300">
</p>

Activities can also sync from Garmin Connect to connected services such as
Strava.

<p align="center">
  <img src="img/Strava_Activity.png" alt="Driving Range Lite golf activity synced to Strava" width="300">
</p>

## Project Layout

- `manifest.xml`: Connect IQ app metadata, supported devices, and permissions.
- `manifest-beta.xml`: beta manifest with the additional `SensorLogging`
  permission.
- `monkey.jungle`: production Garmin project file.
- `monkey-beta.jungle`: beta project file that selects instrumented diagnostics.
- `img/`: screenshots and artwork used by this README and the store listing.
- `resources/fitfields.xml`: Garmin Connect chart and activity-summary metadata.
- `resources/`: app strings, drawables, and launcher icon.
- `source/RangeApp.mc`: app entry point and lifecycle bridge.
- `source/RangeView.mc`: activity recording, high-frequency accelerometer swing
  detection, FIT fields, and main UI.
- `source/RangeDiagnostics.mc`: build-selected production and beta diagnostics.
- `source/RangeDelegate.mc`: in-activity input handling.
- `source/RangeMenuDelegate.mc`: pause menu actions.
- `source/RangeSummaryView.mc`: single-screen saved-activity recap.
- `build.sh`: local helper for building a device `.prg`.
- `build-beta.sh`: local helper for building the instrumented beta `.prg`.
- `export.sh` / `export-beta.sh`: signed production / beta store package exports.
- `export-common.sh`: shared export implementation.

## Requirements

- Garmin Connect IQ SDK.
- Garmin Monkey C extension for Visual Studio Code, recommended for simulator,
  device builds, and store export.
- JDK 17 for the included `build.sh` workflow.
- A private Garmin developer key for signing local builds and store packages.

Do not commit your developer key. This repo ignores `developer_key`, `.der`,
`.key`, and `.pem` files by default.

## Local Build

This repo includes a macOS helper script pointed at the local SDK path currently
used during development:

```sh
~/Library/Application\ Support/Garmin/ConnectIQ/Sdks/connectiq-sdk-mac-9.2.0-2026-06-09-92a1605b2
```

Build for Forerunner 265:

```sh
./build.sh
```

Build for another device listed in `manifest.xml`:

```sh
./build.sh fr965
```

Build the instrumented beta for Forerunner 265:

```sh
./build-beta.sh
```

The production build uses `monkey.jungle` and `manifest.xml`. The beta build
uses `monkey-beta.jungle` and `manifest-beta.xml`; both compile the same app and
swing detector, but select different diagnostics implementations. The beta
manifest matches the production products and adds this permission:

```xml
<iq:uses-permission id="SensorLogging"/>
```

The script writes the `.prg` to `/private/tmp` by default:

```sh
/private/tmp/driving-range-fr265.prg
/private/tmp/driving-range-beta-fr265.prg
```

On this macOS/JDK setup, Garmin's `monkeyc` shell wrapper can abort while
initializing Java AWT. The build script runs `monkeybrains.jar` directly in
headless mode with JDK 17.

## Publishing To Garmin Connect IQ

For Garmin Connect IQ Store submission, export an `.iq` package rather than a
single-device `.prg`.

Test in the simulator and on real hardware before exporting. Use the dedicated
macOS scripts instead of relying on the VS Code Jungle selection:

```sh
sh export.sh       # production: monkey.jungle
sh export-beta.sh  # beta: monkey-beta.jungle
```

Both export all products configured in their respective manifests and create
the gitignored repository-local `exports/` directory automatically. Filenames
include VERSION, build variant, and local date/time (24-hour clock), for example:

```text
exports/driving-range-lite-v1.1.0-prod-20261211-185700.iq
exports/driving-range-lite-v1.1.0-beta-20261211-185710.iq
```

The scripts use the existing SDK path and repository-local `developer_key` by
default, and select JDK 17 unless JAVA_HOME is set. Override paths as needed:

```sh
CONNECTIQ_SDK="/path/to/sdk" GARMIN_DEVELOPER_KEY="/path/to/developer_key" sh export.sh
```

Relative override paths are resolved from the repository root. Keep the original
private signing key outside version control. Failed exports are cleaned up and
existing timestamped files are never overwritten. Upload the resulting package
to the corresponding production or beta listing in the Garmin developer dashboard.
The scripts do not upload or publish automatically.

Generated `.prg`, `.iq`, MIR, cache, debug artifacts and `exports/` are ignored
by Git.

## Swing Detection Debug Logging

The beta build records accelerometer data in two ways:

- Garmin `SensorLogging` is attached to the activity recording session so raw
  accelerometer data is persisted in the saved FIT activity on supported
  devices. This is the primary source for real-watch range testing.
- `System.println()` still emits each listener sample as
  `ACCEL,timestamp_ms,x_mg,y_mg,z_mg,counted` for simulator/device-console
  troubleshooting.

The detector also writes a `Last Swing Sample Timestamp` developer field when
an automatic swing is counted. Its value is the millisecond timestamp from the
specific high-frequency sample that triggered the count. This allows exported
FIT data to be correlated with the detector event even though ordinary FIT
record messages are not written at sub-second frequency.

### Real-watch test workflow

1. Install the beta build and record a normal range activity.
2. Include both real swings and ordinary wrist movements that have caused false
   positives.
3. Save the activity rather than discarding it.
4. Sync the watch to Garmin Connect.
5. Export/download the original FIT activity file and analyze its accelerometer
   sensor data together with `Swing Count` and `Last Swing Sample Timestamp`.

Garmin's `SensorLogging` module is device-dependent. The console `ACCEL`
logging remains in this branch as a secondary debugging path.

These diagnostics are excluded from the production build. Production neither
requests the `SensorLogging` permission nor creates a sensor logger, emits
per-sample `ACCEL` console records, or adds the diagnostic timestamp FIT field.


## Build configuration quality gate

Run from the repository root on macOS or Linux with Python 3.11 or newer:

```sh
python3 -m tests.build_config.validate
python3 -m unittest discover -s tests/build_config -v
```

Both commands use only Python's standard library. No Garmin SDK, Java, network
access, or signing key is needed. A contract violation prints `Build contract
FAILED` and exits nonzero. For another checkout, use
`python3 -m tests.build_config.validate --root /path/to/checkout`.

`tests/build_config/contract.json` is the independent review reference for the
production and beta IDs (initialized from public manifests at `0f58215`),
permissions, selection, normal activity FIT IDs, and diagnostic capabilities.
The validator checks both variants together:

- Literal Jungle manifest selection and annotation exclusions; unknown settings,
  duplicate assignments, variable expansion, device overrides, and alternative
  source/resource paths fail instead of being guessed.
- XML application IDs, permission sets, nonempty matching product lists, and
  normal shared FIT resources.
- Effective source after excluded annotated declarations are removed. Comments
  and strings do not count as executable references. Exactly one diagnostics
  factory must select the expected class. Base and production diagnostics remain
  no-ops; beta retains sensor collection, diagnostic FIT creation/writes, and
  sample logging, with shared call sites still present.
- Production diagnostic capabilities, logging references (including aliases),
  and extra/duplicate FIT field IDs are rejected while ordinary swing-count FIT
  fields and activity creation remain required. Build scripts must select the
  correct Jungle file.

`sh export.sh` and `sh export-beta.sh` validate **both** configurations before
checking the SDK/key or creating output files. The validated contract supplies
`-f` directly to the exporter, eliminating a separate manifest-selection table.
Python 3 must therefore also be installed on the export machine. Extra wrapper
arguments are rejected. The tests execute both wrappers with a fake compiler to
verify selection and ensure failed validation prevents compiler invocation.

### Maintaining the contract

Normal detector thresholds, diagnostic display names, sampling rates, and device
lists are not frozen. Add devices to both manifests. Add new diagnostics inside
`(:beta)` declarations; additional isolated beta fields and logging are allowed.
If a diagnostic API or interface changes, update the capability/method entries
and add a failing production mutation test before adjusting the validator.
New ordinary FIT IDs need explicit classification in `normal_fit_ids`, matching
source and resources, and positive/negative tests. Do not simply regenerate the
contract from changed manifests: review identity and permission changes against
the intended store listings independently.

The source check is a deliberately bounded structural analysis, **not** a Monkey
C compiler, call-graph/data-flow analysis, or proof of runtime behavior. It
supports this repository's literal Jungle files and annotation-based design.
SDK `debug`, `release`, and `test` annotations, stacked annotations, external
barrels, implicit `source-*`/`resources-*` directories, and unsupported FIT ID
expressions require extending the model and tests first. Known API references
are checked even in dead code; arbitrary new diagnostic APIs, indirect calls,
changed field payloads, and conditional removal of runtime behavior still need
code review and device testing. The no-op implementation and factory checks are
intentionally conservative; architectural refactors require reviewing the gate.

### Optional compiled IQ inspection

After a normal local SDK export, inspect the actual package:

```sh
python3 -m tests.build_config.inspect_package --variant prod exports/your-prod.iq
python3 -m tests.build_config.inspect_package --variant beta exports/your-beta.iq
```

This optional command uses a `tar` executable with 7z support (the macOS system
`tar` works with the tested SDK 9.2 exports). IQ files are 7z archives, not ZIP
files. It reads members to stdout internally without extracting files to disk,
checks the compiled manifest's application ID and permissions, and checks every
referenced product's debug class table for the expected diagnostics class and
absence of the opposite variant. Missing programs/debug metadata, unsupported
archive tooling, and mismatched metadata fail explicitly. No key is read or
printed. This checks metadata only: it does not validate signatures, prove that
metadata matches bytecode, establish which source commit produced a package, or
prove absence of all diagnostic execution. Inspect freshly exported artifacts;
do not treat an old package's passing result as verification of new source.
SDK product part numbers may expand one source device into several compiled
entries, so raw package/source device counts are not compared.

CI deliberately runs without the SDK or signing credentials. It does not export
IQ files or run the simulator; package inspection is a separate local check.
Never upload signing keys or test exports as CI artifacts. Use your existing key
for real store exports; disposable keys are suitable only for local compiler
smoke tests and must not be used for store submission.

### Required GitHub checks

`.github/workflows/quality-gates.yml` runs on PRs targeting `master`, pushes to
`master`, and manual dispatch. It publishes two separate checks:

- `Build configuration validation`
- `Validator unit tests`

A repository administrator must add both checks to the `master` ruleset's
**Require status checks to pass** rule (select GitHub Actions as the source),
preferably requiring an up-to-date branch. A workflow file alone does not block
merging. At implementation time, the active `Protect Master` ruleset required a
PR and blocked deletion/force pushes but had **no required status checks**. The
connected GitHub integration cannot administer branch protection (the protection
endpoint returns HTTP 403). This enforcement step remains an administrator task;
no claim is made that a failing check currently prevents merging. Keep existing
rules and review any bypass settings rather than replacing the ruleset.
