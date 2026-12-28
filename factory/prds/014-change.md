# Change PRD — Mealie Manager: plan preferences a
nd plans described in words

## Goal

Today a plan is set up with dates, people, meals
and leftovers, and the app picks recipes only for
 ingredient reuse. The user wants to say what kin
d of meals they want, for example "plan all my lu
nches this week, prioritise low calorie, high pro
tein and low cost", and have the app choose from
the library and the web to match, still reusing i
ngredients.

This change:

- adds three plan preferences: **Lower calorie**,
 **Higher protein** and **Lower cost**;
- gives every recipe a calorie, protein and cost
level (low, medium or high) to choose by;
- has the planner and the web search follow the t
icked preferences, with ingredient reuse deciding
 among recipes that match equally well;
- adds a box where the user describes the plan in
 words, and the AI fills in the plan form from it
;
- counts meals that are already in Mealie on the
plan's dates when working out reuse, so lunches c
an share ingredients with dinners planned earlier
.

The AI still never picks, invents or rewrites a r
ecipe. It reads a description into form settings
and gives recipes level labels. The app's own pla
nner does the choosing.

## Changes to Existing Features

### C1. Plan configuration gains preferences (Cha
nges F03 — AT-002)

- **Today:** the form asks for the start date, da
ys, people, meals and leftovers.
- **New:**
  - The form has a **Preferences** group with thr
ee checkboxes: "Lower calorie", "Higher protein"
and "Lower cost". All are unticked by default.
  - Any combination can be ticked. Each is on or
off; there are no weights between them. (assumed)
  - "Lower cost" needs an AI provider with a mode
l chosen. Without one it is disabled, with the hi
nt "Link an AI provider to plan by cost".
  - "Lower calorie" and "Higher protein" work wit
hout a provider, using the nutrition figures Meal
ie holds (N1).
  - The plan stores its preferences. Regenerate u
ses the same ones, and the plan page shows them n
ext to the plan's dates.
s `Lower calorie · Higher protein`, and Regenerat
e makes another plan with the same two preference
s.
- **Example:** no provider linked → "Lower cost"
is disabled and the hint is shown; the other two
can be ticked.
- **Example:** nothing ticked → the plan is made
exactly as today.
- **Affected tests:** AT-002 gains these examples
. Its existing tests are unchanged.

### C2. The planner follows preferences before re
use (Changes F04, Fixes C5 and C6 — AT-003, AT-02
4, AT-026, AT-042)

- **Today:** the planner picks, in order: fewest
empty slots; on Regenerate, fewest recipes from t
he plan being replaced; highest weighted ingredie
nt reuse; the seed.
- **New:**
  - Each recipe gets **preference points** for th
e plan: for every ticked preference, 2 points at
the wanted level (low calorie, high protein, low
cost), 1 point at medium or when the level isn't
known, and 0 points at the unwanted level (high c
alorie, low protein, high cost).
  - The planner picks, in order: fewest empty slo
ts; on Regenerate, fewest recipes from the plan b
eing replaced; **highest total preference points
over the cooked slots**; highest weighted ingredi
ent reuse; the seed. (assumed: needs your choice.
 The other option is to add the two together, so
a lot of reuse can beat a better-matching recipe.
)
  - Preferences never rule a recipe out. A slot i
s never left empty because the only recipes left
match badly.
  - Meal fit, the no-repeat window and leftovers
work as today. A leftover slot earns no points.
  - With no preference ticked, every recipe has 0
 points and the result is the same as today for t
he same seed.
  - The swap options for a slot list the recipes
with the most preference points first, then by re
use as today. (assumed)
  - The planner stays within today's limits (500
recipes, 5 seconds).
- **Example library** (no staples; levels as give
n):
  ```
  A "Chicken salad":  chicken, lettuce, tomato
  calorie low,    protein high
  B "Chicken wrap":   chicken, lettuce, tortilla
  calorie medium, protein high
  C "Cheese toastie": bread, cheese, ham
  calorie high,   protein medium
  D "Lentil soup":    lentils, carrot, onion
  calorie low,    protein medium
  ```
  - 2 lunches, no preferences → A + B (they share
 chicken and lettuce), as today.
  - 2 lunches, "Lower calorie" → A + D (2 + 2 poi
nts), although A + B shares more.
  - 2 lunches, "Lower calorie" and "Higher protei
n" → A has 4 points, B and D have 3, C has 1. A +
 B and A + D tie on 7 points, and reuse decides:
A + B.
  - 4 lunches, "Lower calorie" → all four recipes
 are planned, C included. No slot is left empty.
- **Example:** a recipe with no known calorie lev
el, with "Lower calorie" ticked → it earns 1 poin
t, the same as a medium recipe.
- **Affected tests:** AT-024 gains these examples
. AT-003, AT-026 and AT-042 keep passing unedited
, because they tick no preference.

### C3. Classification also gives recipe levels (
Changes Fixes N2 and C8 — AT-028, AT-033)

- **Today:** with a provider linked, each recipe
is classified once for meal fit and dish name, an
d each ingredient for canonical name and perishab
ility. The labels are stored, and a recipe is rec
lassified only when it changes in Mealie.
- **New:**
  - The recipe classification also returns three
levels per recipe: calorie, protein and cost, eac
h `low`, `medium` or `high`, judged per serving f
rom the recipe's name and ingredients.
  - The AI is told what the levels mean: calorie
and protein as in N1's ranges; cost as the rough
cost per serving of buying the ingredients (for e
xample lentils and rice are low; steak, prawns an
d salmon are high).
  - They are stored with the other labels and fol
low the same rules: batched, cached, and done aga
in only when the recipe changes in Mealie.
  - A level the AI leaves out or gets wrong (not
one of the three words) is stored as not known. T
he rest of the recipe's labels are still used.
  - If classification fails, the run carries on a
s today with the same notice, and recipes without
 levels are treated as not known.
  - The only AI text the app stores is still URLs
, labels and the chosen model. The level words jo
in the list of labels in `AGENTS.md`.
- **Example:** a library of 40 recipes classified
 before this change → the next plan run classifie
s all 40 once for levels; the run after that clas
sifies none.
- **Example:** the AI answers `"calorie": "very l
ow"` for one recipe → that recipe's calorie level
 is not known; its protein and cost levels and it
s meal fit are stored.
- **Affected tests:** AT-028 gains these examples
. The fake classifier answers level requests. AT-
033's tests are unchanged.

### C4. Web search asks for recipes that match (C
hanges F06, Run fixes C2 — AT-010, AT-035, AT-056
)

- **Today:** the web-search request lists the pla
n's ingredients, the sites and pages to leave out
, and the library's dish names to avoid.
- **New:**
  - When the plan has preferences, the request al
so says so in fixed words: "low in calories", "hi
gh in protein", "cheap to make", for the ones tic
ked.
  - It also names the meals being planned (for ex
ample "lunch"), so a lunch plan isn't offered des
serts or roasts. (assumed)
  - Each web preview gets its levels the same way
 as a library recipe (N1): from nutrition figures
 in the preview when Mealie's scrape returns them
, otherwise from the AI.
  - A preview with 0 preference points on any tic
ked preference (for example a high-calorie page w
hen "Lower calorie" is ticked) is dropped, and co
unts as dropped for the suggestion target, so the
 app asks again for the shortfall within its 3-se
arch limit. A preview whose level isn't known is
kept. (assumed)
  - A suggestion is shown as a swap for a slot wh
en the swap gives the plan more preference points
, or the same points and more reuse. (assumed)
  - The suggestion card shows the same level chip
s as a planned recipe (N2).
- **Example:** a lunch plan with "Higher protein"
 → the request contains "high in protein" and "lu
nch".
- **Example:** "Lower calorie" is ticked and the
mocked LLM returns three valid pages, one classif
ied high calorie → two suggestions are queued, an
d the app searches again for one more.
- **Example:** no preference ticked → the request
 and the results are as today, apart from naming
the meals.
- **Affected tests:** AT-010, AT-035 and AT-056 g
ain these examples. Their existing tests change o
nly where they assert the whole request text.

### C5. Nutrition is no longer out of scope

The main PRD's Out of Scope line "Dietary restric
tions, allergies, nutrition targets and calorie c
ounting" becomes "Dietary restrictions and allerg
ies; calorie or protein targets and counting". Pr
eferences rank recipes by level. The app sets no
targets and adds up no totals.

## New Features

### N1. Calorie, protein and cost levels for ever
y recipe

Every library recipe and every web preview has th
ree levels: **calorie**, **protein** and **cost**
. Each is `low`, `medium`, `high` or not known.

- **From Mealie's nutrition figures, when the rec
ipe has them.** The app reads the recipe's calori
es and protein from Mealie with the rest of the r
ecipe. Mealie holds them as text, so the app take
s the first number in the value (`412`, `412 kcal
` and `31.5 g` all work). A value with no number
counts as missing. The figures are taken as per s
erving. (assumed)
  - Calories per serving: 400 or less is low; ove
r 400 and up to 650 is medium; over 650 is high.
(assumed)
  - Protein per serving: 25 g or more is high; 10
 g or more and under 25 g is medium; under 10 g i
s low. (assumed)
- **Otherwise from the AI** (C3), marked as an es
timate.
- **Cost always comes from the AI.** Mealie holds
 no prices.
- A figure from Mealie always wins over the AI's
level for the same recipe.
- With no provider linked, a recipe without nutri
tion figures has no calorie or protein level, and
 no recipe has a cost level.
- The first plan run after the upgrade reads ever
y recipe from Mealie once to pick up its nutritio
n figures. Later runs read only recipes that chan
ged, as today.
- Only the levels are stored, with where each cam
e from (Mealie or the AI). The app never writes n
utrition back to Mealie.

**How you'd know it works:**
- Example: Mealie has "Chicken salad" with calori
es `350 kcal` and protein `32 g` → calorie low, p
rotein high, neither marked as an estimate.
- Example: calories `400` → low; `401` → medium;
`650` → medium; `651` → high.
- Example: protein `25 g` → high; `24.9 g` → medi
um; `10 g` → medium; `9 g` → low.
- Example: calories `n/a` and no protein value, p
rovider linked, the AI says calorie medium and pr
otein low → both levels are used and marked as es
timates.
- Example: the same recipe with no provider linke
d → calorie and protein not known.
- Example: Mealie says calories `700` and the AI
says low → the level is high.

### N2. Levels and preferences shown on the plan

- Each recipe slot and each suggestion card shows
 a chip for every preference ticked on the plan,
when the level is known: `Low calorie`, `Medium c
alorie`, `High calorie`, and the same three for `
protein` and `cost`. An estimate from the AI ends
 with ` (est.)`, for example `Low calorie (est.)`
.
- A level that isn't known shows no chip. Leftove
r and empty slots show none. A plan with no prefe
rences shows none.
- The summary bar gains one figure per ticked pre
ference: `N of M meals low calorie`, `N of M meal
s high protein`, `N of M meals low cost`, where M
 is the number of cooked slots.
- The figures come from `domain/insights.py`, lik
e the other plan figures, and refresh with every
change to the plan (swap, clear, regenerate, appr
ove).
- The chips use the design tokens. They show the
level in words, not by colour alone.

**How you'd know it works:**
- Example: the "Lower calorie" plan A + D from C2
 → both slots show `Low calorie`, and the summary
 shows `2 of 2 meals low calorie`.
- Example: swap D for C → C's slot shows `High ca
lorie` and the summary shows `1 of 2 meals low ca
lorie`.
- Example: a plan with "Lower cost" where the lev
el came from the AI → the chip reads `Low cost (e
st.)`.
- Example: a plan with no preferences → no level
chips and no extra summary figures.

### N3. Describe the plan in words

Above the plan form there is a text box, **Descri
be your plan**, with a **Fill in** button. The us
er types what they want, and the AI turns it into
 the form's settings. The user checks the form an
d presses **Make plan** as usual. Nothing is plan
ned until they do.

- It needs an AI provider with a model chosen. Wi
thout one the box and button are disabled, with t
he hint "Link an AI provider to describe a plan i
n words".
- The app sends the description to the active pro
vider in one request, with today's local date and
 weekday, and with no web search. The AI may answ
er only with these settings, each optional: start
 date, number of days, people, meals, leftovers,
and the three preferences. It also says whether t
he description asked for anything else.
- The app checks every value against the form's o
wn limits (days 1–14, people 1–12, a non-empty se
t of meals, a valid leftovers choice). A value th
at passes is put in the form. A setting the AI le
ft out, or a value that fails, keeps what the for
m already had.
- The form is always in whole days in a row from
the start date. A description such as "weekdays o
nly" is filled in as the days from the first to t
he last. (assumed)
- Messages (assumed wording):
  - everything was used: `Filled in from your des
cription. Check the settings, then make the plan.
`
  - something was asked for that the form can't d
o, or a value failed the limits: the same message
 followed by ` Some of it isn't supported yet and
 was left out.`
  - the AI call failed or its answer couldn't be
read: `Couldn't read the description. Set the pla
n up below.` The form keeps its values.
- The description stays in the box after **Fill i
n**, so it can be edited and tried again. It is n
ever stored and never logged. Only the form's set
tings are saved, with the plan.
- The description is at most 500 characters. (ass
umed)
- Without JavaScript, **Fill in** is a plain form
 post that shows the same form, filled in.
- How the AI reads loose wording ("this week", "n
ext few days") is left to the AI, and no test ass
erts it.

**How you'd know it works** (in tests, the AI is
a fake):
- Example: today is Monday `2026-12-28`. The desc
ription is "plan all my lunches this week, priori
tise low cal, high protein, and low cost", and th
e fake AI answers start `2026-12-28`, 7 days, mea
ls lunch, all three preferences → the form shows
start `2026-12-28`, days 7, only Lunch ticked, al
l three preferences ticked, people and leftovers
unchanged, and the first message.
- Example: the same description, and "next day's
lunch" was the leftovers choice before → lunch is
 still one of the meals, so it stays selected.
- Example: the fake AI answers days `20` → the da
ys field keeps its value and the message ends wit
h "Some of it isn't supported yet and was left ou
t."
- Example: the description is "5 dinners, vegetar
ian", and the fake AI answers 5 days, meals dinne
r, and that something else was asked for → days 5
, only Dinner ticked, and the message ends with "
Some of it isn't supported yet and was left out."
- Example: the provider returns an error → "Could
n't read the description. Set the plan up below."
, and the form is as it was.
- Example: no provider linked → the box and butto
n are disabled, and the hint is shown.
- Example: after **Fill in**, the database and th
e logs hold no part of the description's text.

### N4. Reuse ingredients from meals already in M
ealie

When a plan is made or regenerated, the app looks
 at the meals already in Mealie's meal plan on th
e plan's dates, and counts their ingredients as p
art of the plan when working out reuse. A week of
 lunches can then share ingredients with the dinn
ers already planned for that week.

- The form has a checkbox, "Reuse ingredients fro
m meals already in Mealie on these dates", ticked
 by default. (assumed)
- Only entries linked to a recipe count. Notes, i
ncluding "Leftovers: …" notes, do not.
- An entry counts when it is on one of the plan's
 dates and is not in a slot this plan is filling.
 (assumed: an entry already sitting in a slot bei
ng planned is left alone and ignored, as today.)
- Their ingredients count:
  - in the planner's reuse score, as if they were
 cooked meals in the plan;
  - in the ingredients the web search is asked to
 use;
  - in the shared-ingredient chips and their `×N`
 counts.
- They do not count in "to buy", are not added to
 the shopping list, and earn no preference points
. The app never changes or deletes them.
- For the no-repeat rule, each one is a cook of t
hat recipe on its date, the same as Mealie's hist
ory. (assumed)
- Under the plan grid, a line reads `Counting N m
eals already in Mealie: <recipe names>`. With non
e, no line is shown.
- The plan remembers which meals it counted, so t
he chips don't change between edits. Regenerate r
eads Mealie again.
- If Mealie can't be read for this, the run fails
 the way it does today when the history can't be
read.

**How you'd know it works:**
- Example: Mealie has "Chicken stir-fry" (chicken
, peppers, rice, soy sauce) as dinner on `2026-12
-29`. A 5-lunch plan from `2026-12-28`, with the
C2 library and no preferences → the plan prefers
A and B, which share chicken with the stir-fry; t
he `chicken` chip counts the stir-fry; and the li
ne reads `Counting 1 meal already in Mealie: Chic
ken stir-fry`.
- Example: the same, with the checkbox unticked →
 the plan is made as today, and there is no line.
- Example: save that plan → Mealie gains the lunc
h entries and a shopping list with the lunch reci
pes' ingredients only. The stir-fry entry is unto
uched.
- Example: Mealie has a note `Leftovers: Beef las
agne` on one of the dates → it isn't counted.
- Example: `no_repeat_days=7` and "Chicken salad"
 is already in Mealie as dinner on `2026-12-29` →
 "Chicken salad" is not planned for lunch on any
of the five days.

## Compatibility

- No breaking changes to routes or `data-testid`s
. The new fields, chips, figures and messages get
 their own `data-testid`s.
- Data migration: new Alembic revisions for the p
lan's preferences and counted meals, and for the
recipe levels and their source.
- Plans made before this change have no preferenc
es and no counted meals, and show as they do toda
y.
- The first plan run after the upgrade is slower
once: it re-reads every recipe from Mealie for nu
trition figures and, with a provider linked, clas
sifies every recipe for levels.
- With no preference ticked and the N4 checkbox u
nticked, a plan is the same as today for the same
 seed.

## Stack Changes

None. No new dependencies.

## Delivery Milestones

Two milestones:

1. **Preferences from the library:** C1, C2, C3,
C5, N1 and N2.
2. **Web, words and existing meals:** C4, N3 and
N4.

## Out of Scope

- Calorie or protein targets, daily totals and ma
cro counting.
- Dietary restrictions, allergies and leaving out
 ingredients ("no fish", "vegetarian"). The descr
ibe box reports these as not supported.
- Real prices, supermarkets or currencies. Cost i
s a rough low, medium or high.
- Weights or an order between the preferences.
- Plans with gaps (weekdays only), or different s
ettings on different days.
- Changing a made plan by typing ("swap Wednesday
 for something lighter"), and any back-and-forth
chat.
- Seeding a plan with ingredients to use up, and
pantry tracking.
- Saved or named plan set-ups, and scheduled plan
s.
- Cooking-time limits.
- Writing nutrition or cost back to Mealie, and e
diting a recipe's levels in the app.
- Letting the AI choose recipes, or storing or sh
owing the AI's own text.

## Environment

- The Mealie contract tests (run in CI against Me
alie v2.8.0) cover reading a recipe's nutrition f
igures, and nutrition in a test-scrape preview wh
en the page has it. If Mealie's test-scrape retur
ns no nutrition, web previews take their levels f
rom the AI only, and that is recorded as a decisi
on.
- Tests use fakes only: the Mealie fake gains nut
rition figures and meal-plan entries on the plan'
s dates; the fake classifier answers level reques
ts; a new fake answers describe-box requests. No
real network, clock or randomness.
- No new accounts or secrets.
