# T067 notes

## Build blocked on file mode
- `fac883f` holds `deploy/docker/deploy.sh` as `100755`; the file on disk is `0644`, so
  `factory-state advance` refuses Build ("uncommitted changes"). The difference is the mode only.
- `git restore` and `chmod +x` were both denied to Build. No other route was tried.
- Fix (needs the human): `chmod +x deploy/docker/deploy.sh`, then resume T067 and advance Build.
- Do not commit the mode back to `100644` to clear the status: the script must stay executable.

## Checks
- Orchestrator re-ran `factory/validate all` on `fac883f`: pass (1950 passed, 37 skipped).
- Not verified: a run against a real Docker daemon; that tests used bash 3.2.
