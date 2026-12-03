# AgentRTX

[![CI](https://github.com/ShubhamSattigeri1/Icarus/actions/workflows/ci.yml/badge.svg)](https://github.com/ShubhamSattigeri1/Icarus/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/agentrtx.svg)](https://pypi.org/project/agentrtx/)
[![Python](https://img.shields.io/pypi/pyversions/agentrtx.svg)](https://pypi.org/project/agentrtx/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> Autonomous CLI for website reconnaissance, route discovery, and browser diagnostics.

AgentRTX browses a website with a real browser, maps its routes, extracts the
interactive elements on every page, captures screenshots, collects browser-side
errors, and writes JSON and HTML reports you can hand to a team.

- 🌐 **Website Discovery** - Crawl and map internal routes using BFS with configurable depth and route limits
- 🔍 **Element Inspection** - Extract buttons, links, forms, inputs, headings, and other interactive elements
- 📸 **Screenshots** - Capture full-page screenshots of discovered routes (PNG, JPEG, WebP)
- 🐛 **Diagnostics** - Collect console errors and failed network requests with correlation IDs
- 🔐 **Authentication Detection** - Identifies HTTP 401/403 challenges and classifies routes as `auth_required`
- 📊 **Reports** - Generate HTML and JSON reports with performance profiling data
- 💾 **History** - SQLite-backed run history with stale session detection and cleanup
- ⚙️ **Configurable** - Environment-based configuration with `.env` support
- 🚀 **CI/CD Ready** - `--quiet` flag for silent operation in pipelines

## Installation

> **Naming:** the PyPI distribution is `agentrtx`. The Python import package is
> `agentrx` and the CLI command is `agentrx`. (`agentrx` is already taken on
> PyPI by an unrelated project.)

### Using uv (recommended)

```bash
# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Run without installing
uvx agentrtx --help

# Or install from source
git clone https://github.com/ShubhamSattigeri1/Icarus
cd agentrtx
uv sync --dev
uv run playwright install chromium
```

### Using pipx

```bash
pipx install agentrtx
```

### Using pip

```bash
pip install agentrtx
playwright install chromium
```

## Quick Start

```bash
# Initialize configuration, output directories, and browsers
agentrx init

# Discover routes on a website
agentrx discover https://example.com

# Run tests (alias for discover)
agentrx test https://example.com

# View run history
agentrx history
```

## Commands

### `agentrx init`

Initialize AgentRTX configuration, create output directories, and install Playwright browsers.

```bash
agentrx init                    # Interactive initialization
agentrx init --force            # Overwrite existing config
agentrx init --no-install-browsers  # Skip browser installation
```

### `agentrx discover`

Discover routes and interactive elements for a website.

```bash
# Basic discovery
agentrx discover https://example.com

# Run with visible browser (non-headless)
agentrx discover https://example.com --headed

# Limit routes and depth
agentrx discover https://example.com --max-routes 10 --max-depth 2

# Output format options
agentrx discover https://example.com --format json    # JSON only
agentrx discover https://example.com --format html    # HTML only
agentrx discover https://example.com --format both    # Both (default)

# Custom output directory
agentrx discover https://example.com --output ./my-output

# Suppress progress output (for CI/CD)
agentrx discover https://example.com --quiet

# Verbose logging
agentrx discover https://example.com --verbose
```

**Route Limit Semantics**: The `--max-routes` limit applies to **total routes discovered** (all statuses: success, timeout, failed, auth_required, skipped), not just successful routes. This ensures predictable resource usage.

### `agentrx test`

Run reconnaissance and browser diagnostics (alias for `discover`).

```bash
agentrx test https://example.com
agentrx test https://example.com --quiet
```

### `agentrx history`

View history of previous runs.

```bash
agentrx history                  # Show last 10 runs
agentrx history --limit 50       # Show last 50 runs
agentrx history --run <run-id>   # Show details for specific run
agentrx history --run <run-id> --verbose  # Show detailed element info
```

### `agentrx cleanup`

Clean up stale sessions and temporary data.

```bash
agentrx cleanup                  # Clean up stale sessions (30 min default)
agentrx cleanup --dry-run        # Preview what would be cleaned
agentrx cleanup --timeout 60     # Custom stale timeout (minutes)
```

### `agentrx stale`

List stale sessions without cleaning them.

```bash
agentrx stale
```

### `agentrx version`

Show version information.

```bash
agentrx version
```

## Configuration

AgentRTX can be configured via environment variables or `.env` file. See `.env.example` for all options.

Key settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `AGENTRX_BROWSER_HEADLESS` | `true` | Run browser in headless mode |
| `AGENTRX_BROWSER_VIEWPORT_WIDTH` | `1280` | Browser viewport width |
| `AGENTRX_BROWSER_VIEWPORT_HEIGHT` | `720` | Browser viewport height |
| `AGENTRX_BROWSER_TIMEOUT_MS` | `30000` | Navigation timeout in milliseconds |
| `AGENTRX_NAVIGATION_WAIT_UNTIL` | `domcontentloaded` | Navigation wait condition |
| `AGENTRX_MAX_ROUTES` | `50` | Maximum routes to discover (total, all statuses) |
| `AGENTRX_MAX_DEPTH` | `3` | Maximum crawl depth |
| `AGENTRX_ALLOWED_DOMAINS` | (empty) | Comma-separated allowed domains |
| `AGENTRX_OUTPUT_DIR` | `./agentrx-output` | Output directory |
| `AGENTRX_SAVE_SCREENSHOTS` | `true` | Save screenshots |
| `AGENTRX_SCREENSHOT_FORMAT` | `png` | Screenshot format (png, jpeg, webp) |
| `AGENTRX_DATABASE_URL` | `sqlite:///./agentrx.db` | SQLite database URL |
| `AGENTRX_LOG_LEVEL` | `INFO` | Log level (DEBUG, INFO, WARNING, ERROR) |
| `AGENTRX_LOG_FILE` | (none) | Optional log file path |
| `AGENTRX_STALE_SESSION_TIMEOUT_MINUTES` | `30` | Minutes before session marked stale |

## Output

Reports are saved to `./agentrx-output/reports/`:
- `recon_<url>_<timestamp>.json` - Structured JSON report with full route data
- `recon_<url>_<timestamp>.html` - Interactive HTML report with tables and profiling

Screenshots are saved to `./agentrx-output/screenshots/`.

Run history is stored in the SQLite database at `./agentrx.db` in the current
working directory (override with `AGENTRX_DATABASE_URL`; `agentrx init` can
write a `.env` that points the database at the output directory instead).

## JSON Report Structure

The JSON report contains:

```json
{
  "base_url": "https://example.com",
  "started_at": "2026-12-03T10:00:00Z",
  "completed_at": "2026-12-03T10:01:30Z",
  "duration_seconds": 90.5,
  "routes": [
    {
      "url": "https://example.com/",
      "title": "Example Domain",
      "depth": 0,
      "parent_url": null,
      "elements": [...],
      "forms": [...],
      "headings": [...],
      "console_errors": [...],
      "failed_requests": [...],
      "screenshot": "screenshots/example_com_20261203_100000.png",
      "navigation_duration_ms": 1250.3,
      "inspection_duration_ms": 45.2,
      "screenshot_duration_ms": 120.1,
      "total_duration_ms": 1415.6,
      "status": "success",
      "error_type": null,
      "error_message": null,
      "requested_url": "https://example.com/",
      "final_url": "https://example.com/",
      "response_received": true,
      "http_status": 200,
      "wait_until": "domcontentloaded",
      "navigation_exception_type": null,
      "navigation_exception_message": null
    }
  ],
  "summary": {
    "total_routes": 10,
    "total_elements": 150,
    "total_forms": 2,
    "total_inputs": 8,
    "total_console_errors": 3,
    "total_failed_requests": 1,
    "total_correlated_incidents": 1,
    "max_depth_reached": 2,
    "successful_routes": 8,
    "timeout_routes": 1,
    "failed_routes": 0,
    "skipped_routes": 0,
    "auth_required_routes": 1
  }
}
```

## Route Status Values

| Status | Description |
|--------|-------------|
| `success` | Page loaded and inspected successfully |
| `timeout` | Navigation timed out (30s default) |
| `failed` | Navigation or inspection failed |
| `skipped` | Route skipped (depth limit, domain filter) |
| `auth_required` | HTTP 401/403 authentication challenge |

## Authentication Handling

When a route returns HTTP 401 or 403, it is classified as `auth_required` and:
- Counts toward the `--max-routes` limit
- No further crawling from that route (no link extraction)
- Reported in summary as `auth_required_routes`
- Navigation diagnostics preserved (requested URL, final URL, HTTP status)

## Performance Profiling

Each run includes detailed timing breakdown:
- Browser startup
- Context creation
- Navigation (per route + total)
- Inspection (per route + total)
- Screenshot capture (per route + total)
- Database persistence
- Report generation
- Crawl orchestration overhead

Navigation time is always measured separately from inspection, screenshot,
persistence, and report-generation time.

Profile summary printed to console and included in JSON report.

## Development

```bash
# Install dependencies
uv sync --dev

# Install Playwright browsers
uv run playwright install chromium

# Run tests
uv run pytest

# Type checking
uv run mypy src/agentrx

# Linting
uv run ruff check .

# Format code
uv run ruff format .

# Optional: install the git hooks
uv run pre-commit install
```

### Continuous integration

CI runs on every push and pull request using GitHub Actions:

| Job | Ubuntu | Windows | Python | Steps |
|-----|--------|---------|--------|-------|
| `quality` | yes | - | 3.12 | `ruff check`, `ruff format --check`, `mypy src/agentrx` |
| `test` | yes | yes | 3.12, 3.13 | `pytest -v` (Chromium installed) |
| `build` | yes | - | 3.12 | `uv build` + wheel content verification |

## Project Structure

```
src/agentrx/
├── cli/              # CLI commands (init, discover, test, history, cleanup, stale, version)
├── config/           # Configuration management (Pydantic Settings)
├── browser/          # Playwright browser engine, navigator, screenshots
├── recon/            # Reconnaissance (collector, crawler, inspector, models)
├── reporting/        # Report generation (HTML, JSON, templates)
├── storage/          # SQLite database (SQLAlchemy models, repository)
├── utils/            # Utilities (URL, logging, timing, profiling)
└── exceptions/       # Custom exceptions
```

## Requirements

- Python 3.12+
- Playwright (Chromium)
- Dependencies: typer, rich, playwright, pydantic, pydantic-settings, sqlalchemy, loguru, jinja2

## Known Limitations

- **Windows Unicode**: Progress bar uses ASCII on Windows without UTF-8 support. Set `PYTHONIOENCODING=utf-8` for full Unicode support.
- **Chromium Only**: Currently supports Chromium via Playwright. Firefox/WebKit not tested.
- **SPA Routing**: Client-side routes (hash/history API) are not discovered automatically.
- **Redirect Chains**: Intermediate redirects not tracked separately (final URL recorded).
- **Authentication**: Only detects HTTP 401/403. Form-based login not automated.
- **No Retries**: Failed routes are not retried. Adjust timeout via `AGENTRX_BROWSER_TIMEOUT_MS` if needed.

## Release notes

See [CHANGELOG.md](CHANGELOG.md) for the full history. AgentRTX follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## License

MIT - see [LICENSE](LICENSE).
