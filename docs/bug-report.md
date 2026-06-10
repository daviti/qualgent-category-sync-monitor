# Bug Report: Test cases missing from category-filtered view

- **App / Platform:** QualGent Web (app.qualgent.ai)
- **Severity:** Medium
- **Area:** Test Management — Categories & Test Cases

## Summary

After creating a category and adding test cases to it, the dashboard shows
the correct test case count for that category, but clicking through to view
the category's test cases displays **nothing**. The same test cases *do*
appear in the global "Test Cases" list immediately.

## Steps to Reproduce

1. Create a new category.
2. Create one or more test cases and associate them with that category.
3. From the dashboard, note the test case count shown for the category.
4. Click into the category to view its test cases.
5. Separately, open the global "Test Cases" list (unfiltered).

## Expected Behavior

The category-filtered view should show the same test cases that were just
created and associated with that category, matching the count shown on the
dashboard.

## Actual Behavior

- The category-filtered view shows **no test cases** (or fewer than
  expected) immediately after creation.
- The global "Test Cases" list shows all of the newly created test cases
  right away.
- After waiting (observed up to ~30 minutes), the test cases eventually
  appear in the category-filtered view.

## Why This Matters

A user who creates a test case, then immediately checks the category view
and sees nothing, will reasonably believe the test case **wasn't saved**.
This can lead to:

- Duplicate test case creation.
- Lost confidence in the platform's reliability.
- Increased support load investigating "missing" data that isn't actually
  missing.

## Possible Causes

- Server-side synchronization delay between the test case store and the
  category index.
- Cache invalidation issue on the category-filtered endpoint.
- Delayed indexing job.
- Frontend refresh/state management not picking up newly created test cases.

## This Repo

[`qg_monitor`](../src/qg_monitor) is a small tool that automates detection of
this exact issue: it polls a category's filtered view against the global
test case list and raises an alert if a test case remains missing from the
category view longer than a configurable SLA. See the [README](../README.md)
for usage. `MockQualGentClient` reproduces the delay so the detection logic
can be exercised without a live QualGent account; pointing
`CategorySyncMonitor` at a real `QualGentClient` implementation would let
this run continuously against the production API as a regression guard for
this bug.
