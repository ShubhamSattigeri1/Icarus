# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Nothing changed yet.

## [1.0.0] - 2026-12-03

First public release of AgentRTX.

### Added

- Website reconnaissance CLI with `init`, `discover`, `test`, `history`, `cleanup`,
  `stale`, and `version` commands.
- Breadth-first route crawler with configurable route limit (`--max-routes`) and
  crawl depth (`--max-depth`).
- DOM inspection of interactive elements, forms, inputs, and headings.
- Authentication detection: HTTP 401/403 responses are classified as
  `auth_required` and reported separately from successful routes.
- Browser diagnostics: console errors and failed network requests, correlated
  into incidents.
- Full-page screenshot capture per discovered route (PNG, JPEG, WebP).
- JSON and HTML report generation, including a phase-by-phase performance profile
  (browser startup, context creation, navigation, inspection, screenshot,
  persistence, report generation, orchestration).
- SQLite-backed run history with stale-session detection and cleanup.
- `--quiet` / `-q` flag on `discover` for non-interactive and CI usage.
- Environment-based configuration with `.env` support (see `.env.example`).
- GitHub Actions CI for Ubuntu and Windows on Python 3.12 and 3.13.
- PyPI publishing workflow based on PyPI trusted publishing (OIDC).

### Changed

- The `--max-routes` limit now counts **all discovered routes** (success,
  timeout, failed, `auth_required`, and skipped) instead of only successful
  routes, so the limit matches the documented behaviour and bounds resource
  usage predictably.
- Packaging moved to a `src/` layout with the Hatchling wheel target
  `packages = ["src/agentrx"]`.
- Console entry point is `agentrx.cli.main:app`.
- Distribution name on PyPI is `agentrtx`; the import package remains `agentrx`
  and the CLI command remains `agentrx`.
- `httpx` moved from runtime dependencies to the development group (it is only
  used by the integration test suite).

### Fixed

- Fixed a `UnicodeEncodeError` crash on Windows consoles that cannot encode
  UTF-8 (for example `charmap` code pages). The progress bar now falls back to
  an ASCII-only renderer when UTF-8 output is unavailable.
- Fixed the wheel build so the HTML report template
  (`agentrx/reporting/html/templates/report.html`) is included in the
  distribution.

### Notes

- Navigation timeout remains 30 seconds by default and uses
  `wait_until="domcontentloaded"`.
- Navigation time is measured separately from inspection, screenshot,
  persistence, and report-generation time.
- Chromium is the only browser engine that has been validated; Firefox and
  WebKit are not tested.

## Versioning policy

- **MAJOR** — incompatible changes: removed or renamed CLI commands, flags, or
  options, changed report schema in a backward-incompatible way, or changed the
  meaning of an existing flag.
- **MINOR** — backward-compatible features: new commands, new optional flags,
  new report fields, or new configuration variables.
- **PATCH** — backward-compatible fixes: bug fixes, dependency updates, and
  documentation corrections that do not change the public interface.

Pre-1.0 releases followed `0.MINOR.PATCH`. From 1.0.0 onward the rules above
apply.

[Unreleased]: https://github.com/ShubhamSattigeri1/Icarus/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/ShubhamSattigeri1/Icarus/releases/tag/v1.0.0
