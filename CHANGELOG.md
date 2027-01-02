# Changelog

iTrace uses calendar versions for new development. Released versions retain
their original numbers. Entries follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed

- Write manuscript verification metrics in the same order across Python hash
  seeds so repeated builds produce identical `manuscript_variables.json` files.

### Security

- Update the locked Pillow dependency to 13.0.0 to clear published high and
  critical decoder advisories.

The changes below target the planned development version.

## [2026.12.31] (planned)

### Changed

- Use the planned date for the package and the development reader. Keep the
  v0.5.0 software DOI and release evidence separate from development builds.
  See [release metadata](docs/releases/v0.5.0/README.md) for the preserved files.

### Fixed

- Align the lockfile with the updated dependency floors. Webcam capture now
  supports MediaPipe Tasks with a [local Face Landmarker model](README.md#webcam-model-setup)
  and keeps legacy Face Mesh available.
- Honor Stop during study detector startup or camera opening before starting
  acquisition. Reject network share paths and model URIs before file access.
- Observe diagnostic `live-html` disconnects during webcam startup. Discard
  late frames and block a new stream until the previous owner exits.
- Regenerate the standard manuscript from the authored sections and pinned
  public evidence. Check the tracked pages, figure links and rendered bytes
  offline. Keep the synthetic review's withheld values and panels separate.

## [0.5.0] - 2026-12-26

### Added

- Docxology public-repository standard surfaces: `docs/`, `docs/manuscript/`,
  `docs/api/`, `docs/guides/`, verification notes, citation metadata, tests/CI
  baseline, and version alignment.
