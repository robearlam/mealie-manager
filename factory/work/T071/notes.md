# T071 notes

- Build committed 0e2f578; validate all passed (1990 passed, 21 skipped). Build also set AT-063 enabled=true in factory/backlog/acceptance.toml.
- Correctness pass: 4 findings (all nits). QA confirmed 1-3 (README wording), rejected 4 (substring test is what the PRD example asks for).
- Not verified: `--help` / `--dry-run` for the deploy scripts were denied by the sandbox; README vs scripts checked by reading only.

## Follow-ups
- README wording polish: say a checkout is needed only for `--build`; upgrade pulls unless `--build` (then `git pull` first); Proxmox update only deploys committed HEAD.
