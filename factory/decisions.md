DAMAGED FILE - DO NOT COMMIT. The T062 QA run (RUN-2026-12-03-T062-QA) overwrote this file by mistake.

To repair: restore the committed version (`git restore factory/decisions.md`), then append everything
below the marker line to the end of it. The committed version lacks only these lines.

----- APPEND AFTER RESTORING -----

## T062 plan (RUN-2026-12-03-T062-PLAN)

- T062 (RUN-2026-12-03-T062-PLAN): A `block_site`/`allow_site` flag counts only when the field equals `on` — that is what the checkbox sends, and other values need no new validation error.
- T062 (RUN-2026-12-03-T062-PLAN): A flag posted for a URL with no valid site is ignored and the action runs as unticked — ADR-022 gives such cards no checkbox, so only a hand-made request can send it.
- T062 (RUN-2026-12-03-T062-PLAN): The two card actions are stacked, each button with its checkbox beside it — both labelled pairs do not fit side by side in a card, and the task asks for "beside its button".
- T062 (RUN-2026-12-03-T062-PLAN): A pending card waiting for read-back shows both checkboxes — it is pending; ticked Deny on it answers "Already imported, so it can't be denied" and changes nothing.
- T062 (RUN-2026-12-03-T062-PLAN): `list_site` lives in `domain/domains.py` — the card label and the service must derive the same value.
- T062 (RUN-2026-12-03-T062-QA): A card waiting for read-back offers "Block <site>" but ticked Deny does not block the site — spec question, non-blocking; ADR-022 puts the checkboxes on every pending card and the "already" answers change nothing, so the code stands.
- T062 (RUN-2026-12-03-T062-QA): Ticked Deny of `x.com` also denies pending `m.x.com` cards even with a narrower allow entry — spec question, non-blocking; ADR-022 specifies `domain_matches` for the pending cards, so the code stands.
