"""QualGent API client interface and a mock implementation.

The real QualGent REST API is reached through ``QualGentClient``. Swapping the
``MockQualGentClient`` used by the demo for a real implementation only
requires implementing the four methods below against ``api.qualgent.ai`` --
the monitor and notifier code do not change.
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

from .models import Category, TestCase


class QualGentClient(ABC):
    """Minimal surface area needed to detect the category/test-case sync bug."""

    @abstractmethod
    def create_category(self, name: str) -> Category:
        """Create a new test case category."""

    @abstractmethod
    def create_test_case(self, name: str, category_id: str) -> TestCase:
        """Create a test case and associate it with a category."""

    @abstractmethod
    def list_test_cases(self) -> list[TestCase]:
        """Return *every* test case (the source of truth, e.g. the global
        Test Cases list)."""

    @abstractmethod
    def list_test_cases_by_category(self, category_id: str) -> list[TestCase]:
        """Return the test cases shown when filtering by a category. This is
        the view that, per the bug report, can lag behind ``list_test_cases``
        for up to ~30 minutes after a test case is created."""


class MockQualGentClient(QualGentClient):
    """In-memory stand-in for the QualGent API.

    Reproduces the reported defect: a test case is immediately visible in
    ``list_test_cases()`` but is withheld from
    ``list_test_cases_by_category()`` until ``sync_delay_seconds`` have
    elapsed since it was created -- modeling a server-side
    indexing/cache-invalidation delay.
    """

    def __init__(self, sync_delay_seconds: float = 1800.0) -> None:
        self.sync_delay_seconds = sync_delay_seconds
        self._categories: dict[str, Category] = {}
        self._test_cases: dict[str, TestCase] = {}
        self._category_ids = itertools.count(1)
        self._test_case_ids = itertools.count(1)

    def create_category(self, name: str) -> Category:
        category = Category(id=f"cat_{next(self._category_ids)}", name=name)
        self._categories[category.id] = category
        return category

    def create_test_case(self, name: str, category_id: str) -> TestCase:
        if category_id not in self._categories:
            raise ValueError(f"Unknown category_id: {category_id!r}")
        test_case = TestCase(
            id=f"tc_{next(self._test_case_ids)}",
            name=name,
            category_id=category_id,
            created_at=datetime.now(timezone.utc),
        )
        self._test_cases[test_case.id] = test_case
        return test_case

    def list_test_cases(self) -> list[TestCase]:
        return list(self._test_cases.values())

    def list_test_cases_by_category(self, category_id: str) -> list[TestCase]:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.sync_delay_seconds)
        return [
            tc
            for tc in self._test_cases.values()
            if tc.category_id == category_id and tc.created_at <= cutoff
        ]
