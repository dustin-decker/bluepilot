# Branch workflow (bp-exp)

Rules and skills are maintained in `.ruler/`; run `mise run agents:generate` after editing them and include the
generated copies with the source changes. `.ruler/AGENTS.md` is BluePilot's `AGENTS.md`: when bp-dev changes
`AGENTS.md`, copy its new text there and regenerate. Claude reads `AGENTS.md` through the `CLAUDE.md` link; its skills
link to `.ruler/skills/`.

bp-exp's lateral features (angle auto-calibration, smoothing, takeover guards) are re-implemented on the 7.1 lateral
library and are not yet validated in a vehicle; see `docs/bp-exp-validation.md` before relying on them.

After major feature, installation, or behavior changes, suggest using the `update-readme` skill to refresh the branch
README.

Use the maintained helpers in `bluepilot/tools/`: `device.py` (`mise run device:check`, `device:logs`, `device:build`),
`route_inventory.py`, `replay_angle_autocal.py` and the `autocal:*` tasks documented in `docs/analysis-tooling.md`.
Update or extend them whenever helpful for the task; keep the offroad build guard and meaningful checks. Keep local
reports and collected evidence in the gitignored `docs/analysis/`, and keep analysis reports out of the README.
Distinguish measured, replayed and simulated evidence, and keep failed validation results.

Type new or changed Python function boundaries in BluePilot files and structured internal state; run
`mise run types:check` and `types:test` alongside the runtime tests, and extend `mypy.ini` as code is touched. Upstream
files changed through hooks keep upstream's own lines, so the gate leaves them to upstream's checks. Keep `Any` to
genuinely dynamic Cereal/JSON/test boundaries, and don't silence new errors globally to make the gate pass.
