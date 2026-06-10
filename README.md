# qg-category-sync-monitor

A small monitor that detects a real bug found in QualGent's Test Management
UI: a test case created under a category appears immediately in the global
**Test Cases** list, but can take up to ~30 minutes to show up when that list
is filtered down to its category. See [docs/bug-report.md](docs/bug-report.md)
for the full write-up.

`CategorySyncMonitor` repeatedly diffs "every test case that should belong to
a category" (the global list) against "what the category-filtered view
actually returns", and raises an alert once a test case has been missing from
the filtered view for longer than a configurable SLA. It also alerts when a
previously-missing test case finally resolves, so you can measure how long
the sync actually took.

## Project layout

- `src/qg_monitor/models.py` — `Category`, `TestCase`, `SyncEvent`, `SyncStatus`
- `src/qg_monitor/client.py` — `QualGentClient` ABC (the API surface the
  monitor needs) and `MockQualGentClient`, an in-memory implementation that
  reproduces the sync delay for demos and tests
- `src/qg_monitor/monitor.py` — `CategorySyncMonitor`, the detection logic
- `src/qg_monitor/notifier.py` — `ConsoleNotifier` (stdout) and
  `SlackNotifier` (incoming webhook)
- `src/qg_monitor/cli.py` — `qg-sync-monitor` CLI, runs the monitor against
  `MockQualGentClient` for an end-to-end demo

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Running the demo

```bash
qg-sync-monitor \
  --test-cases 3 \
  --sync-delay-seconds 10 \
  --sla-seconds 5 \
  --poll-interval-seconds 1 \
  --duration-seconds 15
```

This seeds 3 demo test cases into a category, then polls every second for 15
seconds. With a 10s mock sync delay and a 5s SLA, you'll see `[ALERT]` lines
once each test case has been missing for more than 5 seconds, followed by
`[RESOLVED]` lines once the mock sync delay elapses and the test cases become
visible in the category-filtered view.

Pass `--slack-webhook-url <url>` to send alerts to Slack instead of stdout.

## Using against the real API

`MockQualGentClient` is for demos and tests only. To monitor a real QualGent
category, implement `QualGentClient` (`create_category`,
`create_test_case`, `list_test_cases`, `list_test_cases_by_category`) against
`api.qualgent.ai` and pass it to `CategorySyncMonitor` — the monitor and
notifier code don't need to change.

## Tests

```bash
pytest
```
