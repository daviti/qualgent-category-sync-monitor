from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qg_monitor.client import QualGentClient
from qg_monitor.models import Category, SyncStatus, TestCase
from qg_monitor.monitor import CategorySyncMonitor
from qg_monitor.notifier import Notifier

CATEGORY = Category(id="cat_1", name="Demo Category")


class FakeClient(QualGentClient):
    """Test double giving full control over what's "globally" visible vs.
    what the category-filtered view returns, without depending on real
    time passing."""

    def __init__(self) -> None:
        self.test_cases: dict[str, TestCase] = {}
        self.visible_ids: set[str] = set()

    def create_category(self, name: str) -> Category:
        raise NotImplementedError

    def create_test_case(self, name: str, category_id: str) -> TestCase:
        raise NotImplementedError

    def add_test_case(self, test_case: TestCase, *, visible: bool) -> None:
        self.test_cases[test_case.id] = test_case
        if visible:
            self.visible_ids.add(test_case.id)

    def remove_test_case(self, test_case_id: str) -> None:
        self.test_cases.pop(test_case_id, None)
        self.visible_ids.discard(test_case_id)

    def list_test_cases(self) -> list[TestCase]:
        return list(self.test_cases.values())

    def list_test_cases_by_category(self, category_id: str) -> list[TestCase]:
        return [
            tc
            for tc in self.test_cases.values()
            if tc.id in self.visible_ids and tc.category_id == category_id
        ]


class FakeNotifier(Notifier):
    def __init__(self) -> None:
        self.breaches: list = []
        self.resolutions: list = []

    def notify_breach(self, event) -> None:
        self.breaches.append(event)

    def notify_resolved(self, event) -> None:
        self.resolutions.append(event)


def make_test_case(tc_id: str, age_seconds: float) -> TestCase:
    created_at = datetime.now(timezone.utc) - timedelta(seconds=age_seconds)
    return TestCase(id=tc_id, name=f"TC {tc_id}", category_id=CATEGORY.id, created_at=created_at)


@pytest.fixture
def monitor_factory():
    def _make(sla_seconds: float):
        client = FakeClient()
        notifier = FakeNotifier()
        monitor = CategorySyncMonitor(client, notifier, sla_seconds=sla_seconds)
        return client, notifier, monitor

    return _make


def test_visible_test_case_produces_no_events(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=10), visible=True)

    events = monitor.check_once(CATEGORY)

    assert events == []
    assert notifier.breaches == []
    assert notifier.resolutions == []


def test_missing_test_case_within_sla_produces_no_alert(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=60), visible=False)

    events = monitor.check_once(CATEGORY)

    assert events == []
    assert notifier.breaches == []
    assert "tc_1" in monitor._pending[CATEGORY.id]


def test_missing_test_case_past_sla_triggers_breach(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=1900), visible=False)

    events = monitor.check_once(CATEGORY)

    assert len(events) == 1
    assert events[0].status == SyncStatus.MISSING_FROM_CATEGORY_VIEW
    assert events[0].test_case.id == "tc_1"
    assert notifier.breaches == events


def test_breach_not_repeated_on_subsequent_checks(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=1900), visible=False)

    monitor.check_once(CATEGORY)
    events = monitor.check_once(CATEGORY)

    assert events == []
    assert len(notifier.breaches) == 1


def test_resolution_after_breach_triggers_resolved_and_clears_state(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=1900), visible=False)
    monitor.check_once(CATEGORY)  # triggers the SLA breach

    client.visible_ids.add("tc_1")
    events = monitor.check_once(CATEGORY)

    assert len(events) == 1
    assert events[0].status == SyncStatus.OK
    assert notifier.resolutions == events
    assert "tc_1" not in monitor._pending[CATEGORY.id]
    assert "tc_1" not in monitor._alerted[CATEGORY.id]


def test_pending_state_cleared_when_test_case_deleted(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=1800)
    client.add_test_case(make_test_case("tc_1", age_seconds=60), visible=False)
    monitor.check_once(CATEGORY)
    assert "tc_1" in monitor._pending[CATEGORY.id]

    client.remove_test_case("tc_1")
    monitor.check_once(CATEGORY)

    assert "tc_1" not in monitor._pending[CATEGORY.id]


def test_run_stops_after_duration_and_alerts_once(monitor_factory):
    client, notifier, monitor = monitor_factory(sla_seconds=0)
    client.add_test_case(make_test_case("tc_1", age_seconds=10), visible=False)

    events = monitor.run(CATEGORY, poll_interval_seconds=0.01, duration_seconds=0.03)

    assert len(events) == 1
    assert len(notifier.breaches) == 1
