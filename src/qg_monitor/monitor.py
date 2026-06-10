"""Detection logic for the category/test-case sync delay bug.

The bug: a test case created under a category shows up immediately in the
global Test Cases list, but can take up to ~30 minutes to appear when the
Test Cases view is filtered down to that category. From a user's
perspective, the test case looks like it never saved.

``CategorySyncMonitor`` repeatedly diffs "all test cases that should belong
to a category" against "what the category-filtered view actually returns",
and raises an alert once that gap has persisted longer than ``sla_seconds``.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from .client import QualGentClient
from .models import Category, SyncEvent, SyncStatus, TestCase
from .notifier import Notifier


class CategorySyncMonitor:
    def __init__(
        self,
        client: QualGentClient,
        notifier: Notifier,
        sla_seconds: float = 1800.0,
    ) -> None:
        self.client = client
        self.notifier = notifier
        self.sla_seconds = sla_seconds

        # category_id -> test_case_ids currently missing from that
        # category's filtered view, so we can detect when they resolve.
        self._pending: dict[str, set[str]] = {}
        # category_id -> test_case_ids that have already triggered an SLA
        # breach alert, so we don't spam the same alert on every poll.
        self._alerted: dict[str, set[str]] = {}

    def check_once(self, category: Category) -> list[SyncEvent]:
        """Run a single comparison pass for ``category``.

        Returns every :class:`SyncEvent` produced this pass (both new SLA
        breaches and resolutions). Also calls ``self.notifier`` for those
        events as a side effect.
        """

        now = datetime.now(timezone.utc)
        expected = [
            tc for tc in self.client.list_test_cases() if tc.category_id == category.id
        ]
        expected_ids = {tc.id for tc in expected}
        visible_ids = {
            tc.id for tc in self.client.list_test_cases_by_category(category.id)
        }

        pending = self._pending.setdefault(category.id, set())
        alerted = self._alerted.setdefault(category.id, set())

        events: list[SyncEvent] = []

        for test_case in expected:
            delay = (now - test_case.created_at).total_seconds()

            if test_case.id in visible_ids:
                if test_case.id in pending:
                    event = SyncEvent(
                        test_case=test_case,
                        category=category,
                        status=SyncStatus.OK,
                        checked_at=now,
                        delay_seconds=delay,
                    )
                    self.notifier.notify_resolved(event)
                    events.append(event)
                    pending.discard(test_case.id)
                    alerted.discard(test_case.id)
                continue

            pending.add(test_case.id)

            if delay > self.sla_seconds and test_case.id not in alerted:
                event = SyncEvent(
                    test_case=test_case,
                    category=category,
                    status=SyncStatus.MISSING_FROM_CATEGORY_VIEW,
                    checked_at=now,
                    delay_seconds=delay,
                )
                self.notifier.notify_breach(event)
                events.append(event)
                alerted.add(test_case.id)

        # Drop bookkeeping for test cases that no longer exist at all (e.g.
        # deleted) so these sets don't grow unboundedly.
        pending &= expected_ids
        alerted &= expected_ids

        return events

    def run(
        self,
        category: Category,
        poll_interval_seconds: float,
        duration_seconds: float | None = None,
        sleep=time.sleep,
    ) -> list[SyncEvent]:
        """Poll ``check_once`` every ``poll_interval_seconds``.

        If ``duration_seconds`` is given, stop after that much wall-clock
        time has elapsed; otherwise poll forever.
        """

        all_events: list[SyncEvent] = []
        start = time.monotonic()

        while True:
            all_events.extend(self.check_once(category))

            if duration_seconds is not None and (time.monotonic() - start) >= duration_seconds:
                break

            sleep(poll_interval_seconds)

        return all_events
