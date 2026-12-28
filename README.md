# bp-exp

Thank you to the **BluePilot team** for building and maintaining the Ford-focused foundation this branch depends on—especially [Alan Polk](https://github.com/alan-polk), [tonesto7](https://github.com/tonesto7), [John Christman](https://github.com/jchristman75), Nathan Ingraham, [ghbarker](https://github.com/ghbarker), and [Praeuner](https://github.com/Praeuner), alongside everyone contributing code, testing, and feedback. Credit also belongs to the [sunnypilot](https://github.com/sunnypilot/sunnypilot) and [comma/openpilot](https://github.com/commaai/openpilot) communities whose work makes all of this possible.

`bp-exp` is an experimental branch on [my fork](https://github.com/dustin-decker/bluepilot), built on upstream [BluePilot `bp-dev`](https://github.com/BluePilotDev/bluepilot/tree/bp-dev) (8.0 development) with selected Ford steering and display additions: angle-mode auto-calibration, optional anti-weave smoothing, larger onroad calibration gauges, a steering-delay indicator, lane-positioning/takeover guards, and separate calibration resets. On 7.1 the steering additions were **re-implemented on the new lateral library and have not yet been validated in a vehicle**. It is not an official BluePilot release, and maintenance is **best-effort**, not a promise of stability or support. I'm happy to upstream a PR for changes the BluePilot team wants.

**Overheating on the comma 3X.** BluePilot 8.0 caps the CPU clock at 1.69 GHz while driving to reduce heat. The device can still overheat, especially with live tuning open. Near its thermal limit it can stop operating, including as a dashcam.

<details>
<summary>Installation: device URL and SSH</summary>

Install only while parked, with reliable power and internet. This is experimental driving software; keep a known-good recovery option available.

### Device installation URL

At the comma device's **Custom Software** installation screen, enter:

```text
installer.comma.ai/dustin-decker/bp-exp
```

### Existing BluePilot installation over SSH

Connect with `ssh comma@DEVICE_IP`, replacing `DEVICE_IP` with your device's address. These commands change the update remote to this fork, switch branches, update submodules, and build **before** rebooting. They are for an existing, unmodified BluePilot checkout—not a fresh OS installation.

First inspect local changes:

```sh
cd /data/openpilot && git status --short
```

If there are changes you want to keep, back them up before continuing. Do not force-reset through a conflict or diverged branch.

```sh
cd /data/openpilot &&
git remote set-url origin https://github.com/dustin-decker/bluepilot.git &&
git fetch origin &&
git switch bp-exp &&
git merge --ff-only origin/bp-exp &&
git submodule update --init --recursive &&
scons -j4 &&
sudo reboot
```

On a checkout without a local `bp-exp`, Git normally creates it from `origin/bp-exp`. If any step fails, stop and resolve it; the command chain will not reboot after a failed build. Updating an older 6.x `bp-exp` checkout to this 7.1 branch in place has not been tested; the device installation URL above is the simpler path.

</details>

## What's added in bp-exp

These are additions to this branch's `bp-dev` base, not claims that the underlying features were invented here. Upstream may merge or revise them independently; original commit attribution is preserved in the 6.x history this branch merges.

| Addition | Authors and origin |
| --- | --- |
| **Ford angle-mode auto-calibration and optional anti-weave smoothing**, with calibration evidence/lock gauges. Re-implemented on the 7.1 `bluepilot-lateral` angle controller; off unless enabled in BluePilot settings, and falls back to stock factors without valid calibration. | ghbarker: [auto-calibration #161](https://github.com/BluePilotDev/bluepilot/pull/161), [smoothing #171](https://github.com/BluePilotDev/bluepilot/pull/171), [gauges #172](https://github.com/BluePilotDev/bluepilot/pull/172); 7.1 port by Dustin Decker with Claude Opus 5.5. |
| **Larger, visible onroad autocal gauges**, including comma 3X placement that clears the developer panel with the sidebar open or closed. | Dustin Decker, extending ghbarker's gauges: [onroad placement](https://github.com/dustin-decker/bluepilot/commit/70d8f1f22c), [larger gauges](https://github.com/dustin-decker/bluepilot/commit/8907ca96a7). |
| **Steering-delay calibration indicator:** an onroad icon while the learned steering delay is still being estimated, with a BluePilot visuals toggle. The #175 branding changes are not carried on 7.1. | John Christman: [#175](https://github.com/BluePilotDev/bluepilot/pull/175); 7.1 port by Dustin Decker. |
| **Lane-positioning limits and takeover guards:** press/release debounce, symmetric lane-positioning budget and a real-curve stall floor, re-implemented on the 7.1 controller. The pinion-tolerance widening is not carried; upstream's tolerance is kept. | John Christman, with credited Claude co-authorship: [#194](https://github.com/BluePilotDev/bluepilot/pull/194); 7.1 port by Dustin Decker. |
| **Calibration resets:** Device → Reset Camera Calibration clears camera calibration only, preserving learned steering delay and torque response. BluePilot → Lateral Tuning (Lateral on MICI) has separate steering-delay and learned-torque reset buttons, each requiring offroad confirmation and warning that relearning takes driving time. | Dustin Decker. |
| **Route telemetry and offline analysis tooling:** the controller's runtime angle settings and a bounded AutoCal event history in `controllerStateBP`; route inventory, counterfactual replay, process replay, response identification and simulation in `bluepilot/tools/`. | Dustin Decker. |
| **Frame-rate-independent label scrolling** (48 px/s), from the `bp-dev-models` branch; 7.1 already ships that branch's model selector and download work. | Jason Wen: [sunnypilot #1967](https://github.com/sunnypilot/sunnypilot/pull/1967). |

Development checks cover added and modified Python functions across `bp-exp`: see [tooling setup](docs/analysis-tooling.md).

**Validation limits:** the 7.1 re-implementation has passed unit tests, type checks and lint only; no drive, device install or route replay of it has been made. Earlier 6.x builds, tests and replay checks are kept in [bp-exp validation](docs/bp-exp-validation.md) and do not validate this version. Unit tests and counterfactual replays do not establish real-world steering safety or calibration accuracy.

For the underlying project, see [BluePilot](https://github.com/BluePilotDev/bluepilot) and the [sunnypilot README](README_SP.md). Existing [license terms](LICENSE) and component-specific licenses continue to apply.
