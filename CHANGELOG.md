# Changelog

All notable changes to `itrace` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
