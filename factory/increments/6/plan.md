# Increment Plan — Increment 6

Date: 2026-12-03

## Overview <!-- required -->

One new milestone, M7, as in the change PRD. The three independent reading and planning fixes come
first (T053 to T055; T054 is the riskiest). Then the suggestion service changes in turn (T056,
T057), the shopping-list record (T058, whose migration follows T057's) and card highlighting (T059).
Decisions: ADR-018, ADR-019.

## Acceptance Test Changes <!-- required -->

- **New:** all in M7, each in a new file.
  - AT-041 and AT-045 (T053), AT-042 (T054), AT-046 and AT-047 (T055)
  - AT-043 and AT-044 (T056), AT-048 (T057), AT-049 (T058), AT-050 (T059)
- **Superseded:** AT-034 by AT-045, allowed by the change intake's C5 Behaviour Changes row. The
  superseded file holds no active test and its looser assertions still pass, so it is not edited.

AT-050 needs a way to see highlighting without CSS classes: a highlighted card ingredient carries
`data-shared="true"`. The new tests wrap the Mealie transport themselves, so they do not depend on
new `FakeMealie` helper names.

## Tasks <!-- required -->

| Task | Title | Depends on | Size |
|---|---|---|---|
| T053 | Preview servings and ingredient names | None | M |
| T054 | Best reuse in a complete search | None | M |
| T055 | Local start date and key characters | None | M |
| T056 | Auto-import slots and Find more | None | S |
| T057 | Resumable imports | T056 | M |
| T058 | Shopping-list retry | T057 | M |
| T059 | Card highlighting by canonical name | None | S |

Nothing is carried over. The Docker image change (T055) cannot be checked by `factory/validate`.
