# T069 notes

- Correctness pass: 6 findings (2 important, 4 nit). QA confirmed #1 (no rollback on failed update), #4 (numeric range checks), #5 (no cleanup in create) as non-blocking; treated #2 (update doesn't rewrite unit/uv) and #6 (gateway with dhcp) as spec questions fixed by plan/AC10; rejected #3 (uv installer checksum) as a defect.
- QA verdict: Pass With Minor Issues, no blocking issues.
- Not verified: no real Proxmox run was made. Real-run paths were reviewed by reading only (ADR-026).

## Follow-ups
- Update should re-render the systemd unit and reinstall uv when the Dockerfile changes; stage and swap the source tree on update; range-check `--port` and `--ctid`; run the script once on a real Proxmox host.
