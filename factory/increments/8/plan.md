# Increment Plan — Increment 8

Date: 2026-12-04

## Overview

One milestone, M9 (Skip dishes the library already has), as the change PRD says. T063 delivers dish
names and the drop rule; T064 then adds the names to the search request. The design is ADR-020 as
amended by ADR-023.

## Acceptance Test Changes

- **New:** AT-055 (`test_f54_same_dish.py`, M9, T063) and AT-056
  (`test_f55_search_avoids_dishes.py`, M9, T064). They hold the examples the PRD adds to AT-010 and
  AT-035; those files are not edited. The shared fakes gain `FakeClassifier.dish_name` and
  `fail_dishes`, `FakeUrlFinder.avoid_dishes` and `FinderCall.dish_names`.
- **Superseded:** None.

## Tasks

- T063 — Drop web recipes for dishes the library already has (L).
- T064 — Ask the web search for dishes the library lacks (S, after T063).

Nothing is carried over. T061 and AT-051, dropped in increment 7, are replaced by these; their
numbers are not reused.
