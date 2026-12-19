# Changelog

All notable changes to Garmin Driving Range Lite will be documented in this
file.

The project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Independent production/beta build contract and standard-library Python validator
  for build selection, identities, permissions, device parity, diagnostic isolation,
  and normal activity FIT fields, with positive and negative fixture tests.
- Separate GitHub Actions validation/test checks and mandatory validation before
  either store export. Required-check enforcement needs administrator configuration.
- Optional compiled IQ manifest and diagnostic class metadata inspection, with
  documented SDK, archive-tooling, and static-analysis limitations.

- Dedicated production and beta IQ export scripts with explicit build configurations, versioned timestamped filenames, and a Git-ignored local export directory.
- Configurable SDK and signing-key paths, prerequisite checks, and failed-export cleanup.

## [1.1.0] - 2026-12-11

### Added

- Animated activity save confirmation.
- Dedicated beta build with accelerometer diagnostics and FIT debug logging.

### Changed

- Increased accelerometer sampling frequency up to 100 Hz while retaining the 500 ms UI timer.
- Improved automatic swing detection using a two-stage acceleration pattern and per-sample timestamps.
- Increased swing cooldown to two seconds to reduce duplicate counts.
- Redesigned the post-activity summary with swing count, duration, and calories.
- Improved duration formatting for activities exceeding one hour.
- Separated production and beta diagnostics while maintaining a shared application codebase.

## [1.0.0] - 2026-09-18

### Added

- Initial public release of Garmin Driving Range Lite.
- Golf FIT activity recording with elapsed time, heart rate, and calories.
- Automatic swing counting using accelerometer data.
- Manual swing-count adjustment using the watch's Up and Down buttons.
- Pause, resume, save, and discard controls.
- Garmin Connect integration with a cumulative swing-count chart and final
  swing count in the activity summary.
- Five-page post-activity summary for swings, calories, heart rate, training
  effect, and duration.
- Support for selected Garmin Forerunner, Fenix, Epix, Enduro, Instinct, Venu,
  and vivoactive devices.

[1.1.0]: https://github.com/mccurrymitchell3/garmin-driving-range-lite/releases/tag/v1.1.0
[1.0.0]: https://github.com/mccurrymitchell3/garmin-driving-range-lite/releases/tag/v1.0.0

