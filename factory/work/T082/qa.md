# QA Review — T082: Document the installer and add the MIT licence

Task: T082
Run: RUN-2026-12-24-T082-QA

## Verdict

Pass With Minor Issues

All acceptance criteria are met and `factory/validate all` passes. The non-blocking issues are
README text outside this task's scope, missing third-party licence notices and a release the
maintainer has to publish.

## Acceptance Criteria Review

Task criteria:

| Criterion | Result | Evidence |
|---|---|---|
| AT-074 and AT-075 enabled and pass | Met | The diff removes the six skip markers and the unused `import pytest` lines only; both are `enabled = true` in `factory/backlog/acceptance.toml`; the suite passes. |
| Folders and port match `install/mealie-manager-install.sh` | Met | `/opt/mealie-manager` (lines 34, 69), `/var/lib/mealie-manager` (line 43), `/etc/mealie-manager/env` (line 53), port 6325 (line 70) agree with README lines 129 and 145-146. |
| Only mention of 8000 is the upgrade note in "Docker host" | Met | README line 97 only; `test_f73_port_8000_appears_only_in_the_upgrade_note`. |
| `test_f62_existing_sections_stay` and the other three f68 tests pass unchanged | Met | The diff of those two files only deletes the three superseded tests named in PRD 013. |
| `factory/validate all` passes | Met | Run in this review: 3/3 PASS, 2051 passed, 21 skipped, 12 deselected. The skips include the contract tests (no `MEALIE_TEST_URL`); no criterion here depends on them. |

Plan criteria and PRD 013 checked against the code:

- Command line: README line 124 is exactly the PRD's line, and its URL matches the scripts root in
  `ct/mealie-manager.sh`.
- Defaults: Debian 13, unprivileged, amd64, 2 cores, 2048 MB and 6 GB match
  `ct/mealie-manager.sh` lines 16-22; the hostname follows from `APP` (ADR-028).
- Update text: matches `update_script`. An up-to-date container exits without changes; otherwise
  stop, back up to `mealie-manager.db.backup`, deploy, and restore on failure. A leftover
  `.previous` folder is restored first, which the README warns about. The env file is never written.
- Backup, admin password, HTTPS, install statistics and Mealie's network address are all covered.
- "Published image" has no login step; the `## Deploying` introduction says only the Docker host
  script needs a checkout.
- `LICENSE` is the standard MIT text with `Copyright (c) 2026 robearlam`.
- No heading added, renamed or moved; no script, workflow or app code changed.

No mockup is named by this task, so no screen comparison applies. The installer and `update` have
not been confirmed on real Proxmox (PRD 013 Environment).

## Correctness Pass Findings

1. README.md:77, `latest` may be the v0.1.0 image listening on 8000 — **confirmed in part,
   non-blocking** (issue 1). `git show v0.1.0:Dockerfile` listens on 8000. What GHCR serves was not
   checked. The mismatch comes from T079, already on `main`, not from this task.
2. README.md:208, Backup says all state is in `/data` — **confirmed, non-blocking** (issue 2).
3. README.md:177, Releases still says there are no tags — **confirmed, non-blocking** (issue 3).
4. README.md:148, no update path for `create-lxc.sh` containers — **rejected**: PRD 013 change 1
   records that the old script was never used, so no such containers exist.
5. LICENSE and vendored fonts and htmx — **confirmed in part, non-blocking** (issue 4). The MIT
   file is what PRD 013 F5 asks for, but no font licence text is in the repository. htmx 2 is
   published under 0BSD, which needs no notice.
6. README.md:11, Requirements omits Proxmox VE — **confirmed, non-blocking** (issue 5).

## Issues

No blocking issues.

1. **Medium, non-blocking** — Until a release containing the port change is published, `latest` is
   presumably v0.1.0, which listens on 8000, so `deploy/docker/deploy.sh` from `main` (maps
   `6325:6325`) would fail its health check. Not blocking here: T082 did not cause it, and the fix is
   a maintainer release, which PRD 013 Environment already plans. Publish it before or when the
   repository and package go public.
2. **Low, non-blocking** — README "Backup" (line 208) says all state is in the `/data` volume. That
   is wrong for Proxmox. The Proxmox section gives the right paths, and this section is out of scope.
3. **Low, non-blocking** — README "Releases" (lines 177-178) says there are no tags and `latest` is
   the increment 11 image, although tag `v0.1.0` exists. Older text, out of scope.
4. **Low, non-blocking** — The vendored fonts in `src/mealie_manager/web/static/fonts/` (SIL OFL)
   have no licence text in the repository. Outside this task's scope, but worth adding before the
   repository goes public.
5. **Low, non-blocking** — README "Requirements" does not mention Proxmox VE. Out of scope.

Spec question: fixing issues 2, 3 and 5 here would contradict "Everything else in the README stays"
(PRD 013 change 2). Resolution recorded in the decision log: left for a follow-up.

Candidate follow-up task (see Follow-ups): issues 2 to 5.

### Follow-ups

- **README and licence tidy-up before going public:** make "Backup" cover Proxmox or point to that
  section; drop the "no tags yet" paragraph from "Releases"; add Proxmox VE to "Requirements"; add
  the font licences (and an htmx note if wanted) under `web/static/`.
- **Maintainer:** publish a release with the 6325 change (issue 1), then confirm the install and
  `update` on real Proxmox.

## Test Coverage Review

- AT-074 (five tests) fails without the README change: it requires the install command, paths,
  defaults and the absence of the login and `create-lxc.sh` text. AT-075 fails without `LICENSE`.
- The three deleted tests are the ones PRD 013 supersedes. Their surviving assertions (the three
  subsections, the Docker host texts, `latest`, `sha-`, "release") are carried into AT-074.
- The tests do not compare README values with the scripts, and do not check the full licence text.
  Both were compared by reading in this review.
