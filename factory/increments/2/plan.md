# Increment Plan — Increment 2

Date: 2026-12-01

## Overview

One new milestone, M3 "Designed look", appended after M1 and M2 (the PRD's own single milestone,
unchanged). Order: the frame first (T026: tokens, fonts, nav, focus, Pico removed), then the pure
insights module with the three plan displays (T027), then the plan page and the form and settings
styled in parallel (T028, T029), then the suggestion cards with their saving line (T030), and last
a short browser check of focus, phone width, dark mode and external requests (T031). No migration,
dependency or route changes.

## Acceptance Test Changes

- **New:** AT-014 (designed look and frame, T026), AT-015 (summary bar, T027), AT-016 (shared
  chips, T027), AT-017 (servings line, T027), AT-018 (suggestion saving, T030). All are M3,
  `increment = 2`, in new files `test_f13` to `test_f17` and pending (`skip`) until their task.
- **Superseded:** None. The change intake lists no Behaviour Changes, and AT-001 to AT-013 must
  keep passing unchanged.

## Tasks

M3: T026 Design tokens, fonts and page frame; T027 Plan insights, summary bar, chips and servings
line; T028 Plan page restyle; T029 New-plan form and settings restyle; T030 Suggestion cards and
saving; T031 Restyle browser checks. New epic E8. Nothing carried over from M2.
