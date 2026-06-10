"""Alerting backends for the category sync monitor."""

from __future__ import annotations

import json
import urllib.request
from abc import ABC, abstractmethod

from .models import SyncEvent


class Notifier(ABC):
    @abstractmethod
    def notify_breach(self, event: SyncEvent) -> None:
        """Called the first time a test case has been missing from its
        category view for longer than the configured SLA."""

    @abstractmethod
    def notify_resolved(self, event: SyncEvent) -> None:
        """Called once a previously-missing test case finally appears in its
        category view."""


class ConsoleNotifier(Notifier):
    """Prints alerts to stdout. Default backend, always available."""

    def notify_breach(self, event: SyncEvent) -> None:
        print(
            f"[ALERT] '{event.test_case.name}' ({event.test_case.id}) has been "
            f"missing from category '{event.category.name}' for "
            f"{event.delay_seconds:.0f}s -- exceeds SLA"
        )

    def notify_resolved(self, event: SyncEvent) -> None:
        print(
            f"[RESOLVED] '{event.test_case.name}' ({event.test_case.id}) appeared in "
            f"category '{event.category.name}' after {event.delay_seconds:.0f}s"
        )


class SlackNotifier(Notifier):
    """Posts alerts to a Slack incoming webhook.

    Uses only the standard library so the project has zero runtime
    dependencies.
    """

    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url

    def _post(self, text: str) -> None:
        body = json.dumps({"text": text}).encode("utf-8")
        request = urllib.request.Request(
            self.webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()

    def notify_breach(self, event: SyncEvent) -> None:
        self._post(
            f":rotating_light: Test case *{event.test_case.name}* "
            f"({event.test_case.id}) has been missing from category "
            f"*{event.category.name}* for {event.delay_seconds:.0f}s "
            f"(SLA breached)."
        )

    def notify_resolved(self, event: SyncEvent) -> None:
        self._post(
            f":white_check_mark: Test case *{event.test_case.name}* "
            f"({event.test_case.id}) is now visible in category "
            f"*{event.category.name}* (took {event.delay_seconds:.0f}s)."
        )
