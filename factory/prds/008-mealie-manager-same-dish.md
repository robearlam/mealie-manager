# Change PRD — Mealie Manager: Skip dishes the library already has

## Goal

Web search suggests dishes the library already has. For example, it suggests a web "Easy Chicken Fried Rice" when Mealie already holds "Chicken Fried Rice", or a "Classic Lasagna" next to the library's "Lasagne". The app treats a web recipe as already in the library only when its URL matches, so the same dish from another site gets through. The user doesn't want duplicate dishes.

This was change C1 of the "Web recipe feedback" PRD (007). That increment delivered C2, C3 and C4, and C1 was dropped from it. This PRD delivers C1 on its own, with the same requirements.

## Changes to Existing Features

### C1. Web suggestions skip dishes the library already has (Changes F06 — AT-010, AT-035)

- **Today:** a web URL is dropped as "already in the library" only when its URL matches a library recipe's source URL. A recipe for the same dish from another site, or under a slightly different title, is suggested.
- **New:**
  - A web recipe is also dropped when it's the same dish as a recipe already in the library.
  - "The same dish" is decided by the active AI provider (web suggestions already need one):
    - Each library recipe gets a short canonical dish name, such as `chicken fried rice` or `lasagne`. It's classified once and stored with the other labels, like meal fit, and a recipe is reclassified only when it changes in Mealie.
    - Each web preview's title is given a dish name the same way. A web recipe whose dish name equals a library recipe's dish name is dropped.
    - The AI is asked to use one spelling for regional variants (lasagne/lasagna) and to leave out words like "easy", "classic" or "best".
  - The web-search request also lists the library's dish names and asks for other dishes, so fewer searches are wasted.
  - Dropped duplicates count as dropped for the suggestion target (Run fixes C2): the app asks again for the shortfall, up to its 3-search limit.
  - If dish-name classification fails, the run carries on with URL matching only, and the plan shows the classification notice it shows today.
- **Example:** the library holds "Chicken Fried Rice". The LLM returns a page titled "Easy Chicken Fried Rice (15 minutes)" from another site → it isn't suggested.
- **Example:** the library holds "Lasagne". A page titled "Classic Beef Lasagna" → not suggested.
- **Example:** the library holds "Chicken Fried Rice". A page titled "Egg Fried Rice" → suggested (a different dish).
- **Example:** dish-name classification fails → URL matching only, a page for a library dish may be suggested, and the plan shows the classification notice.
- Borderline titles (for example "Chicken Stir-Fry with Rice" against "Chicken Fried Rice") are left to the AI, and no test asserts one.
- **Affected tests:** AT-010 and AT-035 gain these examples. Their existing tests are unchanged, except that a fake classifier now also answers dish-name requests.

## New Features

None.

## Compatibility

- No breaking changes to routes, forms or `data-testid`s.
- Data migration: a new Alembic revision to store the canonical dish name label. Existing recipes get their dish name on the next plan, through the normal "classify what's new or changed" step.

## Stack Changes

None.

## Delivery Milestones

One milestone.

## Out of Scope

- Finding and merging duplicate recipes that are already in the Mealie library.
- Changing how URL matching works today.

## Environment

None.
