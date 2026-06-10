"""Command-line entry point for the category sync monitor.

Runs the monitor against ``MockQualGentClient`` so the bug -- and its
detection -- can be demonstrated end-to-end without a real QualGent account.
Swap in a real ``QualGentClient`` implementation for production use.
"""

from __future__ import annotations

import argparse

from .client import MockQualGentClient
from .monitor import CategorySyncMonitor
from .notifier import ConsoleNotifier, Notifier, SlackNotifier


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qg-sync-monitor",
        description=(
            "Monitor a QualGent category for test cases that are visible in "
            "the global Test Cases list but missing from the category-"
            "filtered view for longer than the configured SLA."
        ),
    )
    parser.add_argument(
        "--test-cases",
        type=int,
        default=3,
        help="Number of demo test cases to seed into the category (default: 3)",
    )
    parser.add_argument(
        "--sync-delay-seconds",
        type=float,
        default=1800.0,
        help=(
            "How long MockQualGentClient withholds new test cases from the "
            "category-filtered view, simulating the reported bug "
            "(default: 1800)"
        ),
    )
    parser.add_argument(
        "--sla-seconds",
        type=float,
        default=1800.0,
        help="How long a test case may be missing before alerting (default: 1800)",
    )
    parser.add_argument(
        "--poll-interval-seconds",
        type=float,
        default=5.0,
        help="Seconds to wait between checks (default: 5)",
    )
    parser.add_argument(
        "--duration-seconds",
        type=float,
        default=None,
        help="Stop after this many seconds (default: run forever)",
    )
    parser.add_argument(
        "--slack-webhook-url",
        default=None,
        help="If set, send alerts to this Slack incoming webhook instead of stdout",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_arg_parser().parse_args(argv)

    client = MockQualGentClient(sync_delay_seconds=args.sync_delay_seconds)
    category = client.create_category("Demo Category")
    for i in range(args.test_cases):
        client.create_test_case(f"Demo Test Case {i + 1}", category.id)

    notifier: Notifier
    if args.slack_webhook_url:
        notifier = SlackNotifier(args.slack_webhook_url)
    else:
        notifier = ConsoleNotifier()

    monitor = CategorySyncMonitor(client, notifier, sla_seconds=args.sla_seconds)

    print(
        f"Watching category '{category.name}' ({category.id}) -- "
        f"{args.test_cases} test case(s) seeded, "
        f"sync delay={args.sync_delay_seconds:g}s, "
        f"SLA={args.sla_seconds:g}s, "
        f"polling every {args.poll_interval_seconds:g}s"
    )

    monitor.run(
        category,
        poll_interval_seconds=args.poll_interval_seconds,
        duration_seconds=args.duration_seconds,
    )


if __name__ == "__main__":
    main()
