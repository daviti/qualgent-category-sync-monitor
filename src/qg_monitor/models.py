"""Data models shared by the QualGent client and the sync monitor."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


@dataclass(frozen=True)
class Category:
    id: str
    name: str


@dataclass(frozen=True)
class TestCase:
    id: str
    name: str
    category_id: str
    created_at: datetime


class SyncStatus(str, Enum):
    OK = "ok"
    MISSING_FROM_CATEGORY_VIEW = "missing_from_category_view"


@dataclass
class SyncEvent:
    """Result of comparing the source-of-truth test case list against a
    category-filtered view for a single test case."""

    test_case: TestCase
    category: Category
    status: SyncStatus
    checked_at: datetime
    # Seconds elapsed between test case creation and this check.
    delay_seconds: float
