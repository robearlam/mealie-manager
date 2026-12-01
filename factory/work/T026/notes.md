# T026 notes

- Plan written and advanced.
- Build wrote build.md but could not commit: the plan requires deleting `src/mealie_manager/web/static/pico.classless.min.css`, and `git rm` / `rm` are denied by the allowlist (I was denied too). Only `test_f13_pico_css_is_gone` fails (1 failed, 1051 passed, 34 skipped).
- Not done by Build: slice 5 visual pass, packaging check for `static/fonts/`, commit.
- Parked. To resume: delete the Pico file, then `factory-state resume T026` and let Build finish, rerun `factory/validate all`, and commit.
- Not verified by me: the Build agent's test results and the font sha256 pinning.
