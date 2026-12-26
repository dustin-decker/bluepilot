# Offline analysis tooling

Run `mise run tooling:setup` once, then `mise run tooling:check`. Setup runs `tools/op.sh setup` (submodules, locked Python dependencies with uv, LFS assets) and builds the native parameter and messaging modules with SCons. Set `BP_BUILD_JOBS` to control build parallelism (default 4).

For Linux process replay, open this repository in the supplied devcontainer. Its build context contains only `.devcontainer/`; private logs and reports are not baked into the image. The container keeps its Python environment in `/opt/venv`, separate from the host `.venv`. Native `.so` files are built in the workspace: rebuild when switching between Linux and macOS. Prefer a separate checkout for the container if you use both concurrently. No device access or privileged container is required.

All commands below accept `--help` and require explicit input/output paths. Keep evidence and reports under gitignored `docs/analysis/`. The inventory must already contain only the requested date/timezone window; extraction does not infer “today.” The tools live in `bluepilot/tools/`.

| mise task | Purpose |
|---|---|
| `autocal:extract` | Read chronological rlogs from an inventory into per-route NumPy caches and metadata. Ford CAN-FD message 982, bus 0 only. |
| `autocal:diagnose` | Plot straight-road oscillation candidates and extract clean five-second response windows. Diagnostic plots retain driver-torque flags; calibration windows exclude driver input. |
| `autocal:confidence` | Bootstrap whole evidence runs, compare directions/speeds, and leave each route out. Requires the vehicle's platform gain. |
| `autocal:replay` | Counterfactual replay of the angle strategy with AutoCal armed, fed from the logged `carControlSP.lateralInputs`, in throwaway Params. Shows admissions and rejections; not a calibration. |
| `autocal:process-replay` | Run the real `card` process through openpilot's process replay with recorded Params, `lateralDelay`, `vehicleParameters` and `carControlSP`. Run from the exact desired source revision. |
| `autocal:identify` | Fit a stable second-order command-to-wheel response, validate on held-out routes, and test its cascade with openpilot's VehicleModel. |
| `autocal:simulate` | Feed the actual angle strategy through the fitted actuator and VehicleModel, returning simulated yaw to the strategy. Prescribed reference, not camera/planner simulation. |

`bluepilot/tools/route_inventory.py` selects local routes by recorded wall time (see `--help`), and `bluepilot/tools/device.py` (`mise run device:check`, `device:logs`, `device:build`) inspects a comma device over SSH; its build refuses to run while the device is onroad.

Example:

```sh
mise run autocal:extract -- --inventory docs/analysis/run/inventory.jsonl --logs /path/to/rlogs --output docs/analysis/run/cache
mise run autocal:diagnose -- --cache docs/analysis/run/cache --output docs/analysis/run
mise run autocal:identify -- docs/analysis/run/response_windows.npz --metadata docs/analysis/run/cache/metadata.json --output docs/analysis/run/response-model.json
mise run autocal:confidence -- docs/analysis/run/accepted-samples.json --platform-gain 0.95 --output docs/analysis/run/confidence.json
mise run autocal:replay -- --strength 2.5 /path/to/segment/rlog.zst
mise run autocal:process-replay -- /path/to/segment/rlog.zst --output docs/analysis/run/native-replay
mise run autocal:simulate -- --log /path/to/segment/rlog.zst --model docs/analysis/run/response-model.json --revision "$(git rev-parse HEAD)" --output docs/analysis/run/simulation
```

Confidence input rows are `[route, monotonic_seconds, speed_mps, command_curvature, measured_curvature, actual_applied_gain, positive_weight]`, exported from accepted AutoCal samples. Preserve chronology and the actual historical gain. Groups separated by more than two seconds are evidence runs, not necessarily distinct turns. The reported factors are unclamped so unstable fits remain visible.

The counterfactual replay reads the logged lateral inputs and PSCM limit (`controllerStateBP.lateral.pscmLimit`), but the recorded vehicle response belongs to whichever controller drove the route, so its admissions are not calibration estimates. Process replay restores the route-start parameter snapshot; manual mid-route setting changes and filter history can prevent exact wire equivalence. Compare a warmed-up historical replay with the original before interpreting a changed controller. Process replay uses isolated local Params and sends no commands to the vehicle.

Identification removes window means for transient validation and is observational, not a causal actuator measurement. Its discrete input delay is not the total steering delay. The simulated plant must beat held-out baselines before its results can inform settings. Scripts never apply calibration, restore confidence, enable on-vehicle maneuver testing, or deploy code.

## Route telemetry

New routes include the controller's runtime angle factors, dampening, anti-weave toggle/strength/effective state, and requested AutoCal enable/lock settings in `controllerStateBP` (`angleLowSpeedFactor` … `angleAutoCalLock`). Require `angleTuningValid` before interpreting these additions: older logs default to false, as do frames from a non-angle controller. Anti-weave strength 1.0 is passthrough even with its toggle on.

`angleAutoCalState` contains live confidence, apex counts, rejection counters, and verification status. `angleAutoCalEvents` is versioned JSON with the latest 16 settings/lifecycle events (arm, phase, reset, unlock, manual factor edit, nudge, lock, error). Each has a sequence number and monotonic timestamp in nanoseconds. History persists across AutoCal resets, repeats in ten-frame bursts once per second in the 100 Hz rlog stream, spanning the 10× qlog decimation, and restarts with the card process. Empty event fields mean no update; forward-fill within a controller session. Deduplicate by timestamp/sequence, retaining the latest copy of an aggregate; identical recurring errors retain their first timestamp plus a count/last timestamp, and sequence gaps indicate overwritten events. This bounded history improves short-event capture but is not a durable event journal. Settings snapshots include lane positioning and centering controls; factor fields use the controller's current values rather than the Params cache.

Replay and simulation outputs record actual checkout HEAD, dirty/untracked status, and tracked diff statistics separately from a supplied revision label. Archives without their own Git metadata are explicitly unverified; keep their source archive and checksum with the evidence. A dirty tree is not an exact committed-revision run.

## Python API and type checks

`mise run types:check` first runs pinned mypy on the strict tool and UI-helper modules listed in `mypy.ini`, then checks every Python addition or modified function body against `bp-dev` (`origin/bp-dev`, then `upstream/bp-dev`, then a local `bp-dev`). Upstream files changed through BluePilot hooks (listed in `.github/bluepilot-hooks.txt`) keep upstream's own lines and are left to upstream's checks. The branch gate follows imports silently, accepts only validated dynamic Cereal/JSON boundaries, and retains a pre-existing diagnostic only when a merge-base worktree proves the same path, qualified function, source line, and message. It includes untracked additions and fails on malformed paths, syntax, or configuration errors.

`mise run types:test` verifies that the checker rejects removed Params methods and unsupported logger keyword arguments. On 7.1 `Params` is a pure-Python module, so the old native-stub probes are gone. The strict and branch gates run in the BluePilot types CI workflow. Missing external/generated bindings and validated heterogeneous JSON still use dynamic types; runtime validation and native integration tests remain required. Mypy is a development/CI tool and is not run by the device manager.
