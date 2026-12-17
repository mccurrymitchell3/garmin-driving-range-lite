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
- `tests/build_config/`: reviewable build contract, validator, and automated tests.
- `.github/workflows/quality-gates.yml`: GitHub Actions quality checks.

## Requirements

- Garmin Connect IQ SDK.
- Garmin Monkey C extension for Visual Studio Code, recommended for simulator,
  device builds, and store export.
- JDK 17 for the included `build.sh` workflow.
- Python 3.9+ for the build configuration validator and export scripts (CI uses 3.11).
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

Both run the same build configuration validator as CI before invoking Garmin's
compiler; a failed check stops the export. Both export all products configured in their respective manifests and create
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

## Build Configuration Quality Gates

From the repository root on macOS (no Garmin SDK or signing key needed):

```sh
python3 -m tests.build_config.validate
python3 -m unittest discover -s tests/build_config -v
```

The first command checks the real checkout; the second uses temporary copies
to exercise both valid and invalid configurations, including the export
scripts with a fake compiler. Neither modifies the actual manifests.

The independently maintained `tests/build_config/contract.json` records the
registered production/beta app IDs, Jungle selections, required shared and
beta-only permissions, production FIT field IDs/names, and diagnostics
interfaces/capabilities. The registered IDs are public app identifiers, not
signing credentials. The validator checks both variants together:

- Jungle manifest selection and annotation exclusions, with no unmodeled
  overrides; manifest IDs, device parity, application attributes, and permissions.
- Shared diagnostics interface and selected factory/implementation, normal
  swing-count FIT fields, beta sensor logging, additional diagnostic FIT
  fields and console logging, and absence of those logging APIs and
  unapproved FIT fields in production-selected code.
- Pre-export selection of the intended Jungle file.

The gate is intentionally independent of swing thresholds, sample rates, exact
device lists, and beta FIT field names. New devices may be added to both
manifests without editing the contract. New beta-only diagnostics should be
isolated behind top-level `(:beta)` annotations and the diagnostics interface;
keep the production implementation a no-op. Review changes to the contract
alongside code (for example, new normal FIT fields or intentionally changed
diagnostic capabilities). New Jungle directives, nested build annotations,
dynamic FIT field IDs, or other source selection layouts require extending the
validator and its tests before use. Production console logging is disallowed
by this conservative policy; if ordinary operational logging is later needed,
define and test a narrowly scoped allowance rather than disabling the gate.

### GitHub Actions and merge protection

The **Quality gates** workflow runs on every PR targeting `master` and on
pushes to `master`. Its independent jobs are **Build configuration validation**
and **Validator unit tests**. In repository branch protection or a ruleset
for `master`, require both status checks to pass before merging. Enable
the rule after the checks first appear on a PR. Workflow YAML alone does
not make a check required.

For a first-time end-to-end verification, open a disposable PR targeting
`master` that changes one manifest selection to the wrong variant while
leaving the workflow and validator intact. Confirm the configuration job
fails and GitHub blocks merging; close the disposable PR without merging it.
The automated negative tests cover the Python validator and the local export
barrier, not actual GitHub branch protection.

### Signed package and hardware verification

CI is SDK-free and uses no signing credentials. The validator is a static
check of the supported source layout, not a full Monkey C parser/compiler,
binary inspection, or runtime guarantee. Before publishing a release:

1. On the Mac, export both variants using the scripts above and confirm the
   compiler succeeds for every configured device.
2. Inspect each IQ archive locally with a tool that supports 7z (e.g.
   `7z l exports/<filename>.iq` or an archive utility); extract to a temporary
   directory and inspect package metadata for the expected registered
   application ID and supported device entries. Check production and beta
   separately against the contract. Do not upload the beta to the production
   listing. Archive contents and metadata formats may vary by SDK version.
3. Install both builds on a supported watch and save a short activity. Verify
   both preserve the normal swing count and activity data, only beta adds
   diagnostic FIT timestamps/raw sensor data on supported devices, and
   production has no beta console sample stream. Binary string searches may
   help spot known diagnostics but are not proof of their absence.

Keep signing keys and test FIT files out of this quality-gate workflow.
Swing-detector regression testing is a separate quality gate.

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
