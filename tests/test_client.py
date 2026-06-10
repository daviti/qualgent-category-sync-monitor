import time
from datetime import timezone

import pytest

from qg_monitor.client import MockQualGentClient


def test_create_category_assigns_unique_ids():
    client = MockQualGentClient()

    cat1 = client.create_category("A")
    cat2 = client.create_category("B")

    assert cat1.id != cat2.id
    assert cat1.name == "A"
    assert cat2.name == "B"


def test_create_test_case_requires_known_category():
    client = MockQualGentClient()

    with pytest.raises(ValueError):
        client.create_test_case("My Test", category_id="does-not-exist")


def test_create_test_case_associates_with_category():
    client = MockQualGentClient()
    category = client.create_category("Category")

    test_case = client.create_test_case("My Test", category.id)

    assert test_case.category_id == category.id
    assert test_case.created_at.tzinfo is timezone.utc


def test_list_test_cases_returns_all_immediately():
    client = MockQualGentClient(sync_delay_seconds=1800)
    category = client.create_category("Category")

    test_case = client.create_test_case("My Test", category.id)

    assert client.list_test_cases() == [test_case]


def test_list_test_cases_by_category_withholds_new_test_cases():
    """Reproduces the reported bug: a freshly created test case is absent
    from the category-filtered view even though it exists in the global
    list."""
    client = MockQualGentClient(sync_delay_seconds=1800)
    category = client.create_category("Category")
    client.create_test_case("My Test", category.id)

    assert client.list_test_cases_by_category(category.id) == []


def test_list_test_cases_by_category_eventually_shows_test_case():
    client = MockQualGentClient(sync_delay_seconds=0.05)
    category = client.create_category("Category")
    test_case = client.create_test_case("My Test", category.id)

    time.sleep(0.1)

    assert client.list_test_cases_by_category(category.id) == [test_case]


def test_list_test_cases_by_category_filters_by_category():
    client = MockQualGentClient(sync_delay_seconds=0)
    cat_a = client.create_category("A")
    cat_b = client.create_category("B")
    tc_a = client.create_test_case("Test A", cat_a.id)
    client.create_test_case("Test B", cat_b.id)

    assert client.list_test_cases_by_category(cat_a.id) == [tc_a]
