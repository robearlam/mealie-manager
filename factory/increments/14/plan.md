# Increment Plan — Increment 14

Date: 2026-12-28

## Overview

Two milestones, as the change PRD proposes. M17 (preferences from the library) comes first: the
levels, the preference points in the planner and the plan page displays are what M18 builds on. M18
(web, words and existing meals) is planned when M17 finishes. One change to the PRD's split: N2's
chips on suggestion cards move to M18, because web previews get levels only with C4.

Order in M17: T083 (levels from Mealie, preferences and the planner; the riskiest part), T084
(chips and figures), then T085 (AI levels and cost).

The fixed request words (C4), the level definitions told to the AI (C3) and the describe request
are not visible through the fakes; adapter tests cover them. The contract tests run only in CI.

## Acceptance Test Changes

- **New:** AT-076 and AT-077 (M17, T083), AT-078 and AT-079 (M17, T084), AT-080 (M17, T085),
  AT-081, AT-082 and AT-083 (M18, tasks set when it is planned).
- **Superseded:** None.

The PRD's "gains these examples" for AT-002, AT-024, AT-028, AT-010, AT-035 and AT-056 are covered
by the new files; the existing files are unchanged. N4's first example is tested with a two-recipe
library, where the counted stir-fry actually decides the choice (change intake, conflict 4).

## Tasks

- T083 Plan by Lower calorie and Higher protein using Mealie's figures (L).
- T084 Show level chips and preference figures on the plan (M).
- T085 Give recipes levels from the AI, including cost (M).

Nothing is carried over.
