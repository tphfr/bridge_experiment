# Current footbridge research state

Updated 2027-01-02 04:23 +08:00. [Recovery](sessions/2027-01-02-042055-restore.md) restored the ten-section files from be0ff11. All 24 tests and the saved span10 audit passed again. [Ten sections and momentum](sessions/2027-01-02-032145-ten.md). [50 walkers](sessions/2027-01-02-023136-fifty.md), [Crowd replay](sessions/2027-01-02-021516-crowd-view.md), [Five-walker segments](sessions/2027-01-02-005429-segments.md), [timed viewer](sessions/2027-01-02-001214-viewer.md), [gait](sessions/2027-01-01-225749-gait.md), [bootstrap](sessions/2026-12-29-161311-bootstrap.md), [GUI viewer](sessions/2026-12-29-171631-gui-viewer.md). [Usage](../../USAGE.md), [diagnosis](../diagnosis.md), [evidence](../../results/evidence.md), [README](../../README.md).

## Objective and scope

Identify structural, crowd and walking factors that initiate or amplify lateral bridge motion. Keep balance feedback distinct from entrainment and phase order a measured outcome. No human mechanism, critical population or gait validity has been established. The five-robot experiment is illustrative, with rigid translating sections rather than an FEM model or pedestrian behavior. Session baseline a25be95. Raw simulation outputs are local.

## Ten-second benchmark

- Run `py -3.15 scripts/run_isaac.py scripts/crowd.py --robots 50 --segments 10 --gui` or replay with `--replay results/crowd/span10 --hold`. Windows CPU simulation took about 16 minutes with a concurrent regression. Replay rendered 461 frames in 10.015 s (.kit/spanReplay.log).
- 40 x 15 m, 3.5 m row and 2.4 m lane pitch. Retained per-section spring and mass for illustration. Narrow trial ten50 lost two robots off the side. No steering or calibrated ankle inertia. Do not infer real pedestrian response.
- Seed 42, span10 passed 5000 rows, 100 feet on 10 sections, 5.27?6.67 m travel, 4.65?8.07 mm section peaks, 0.0004185 N s worst residual (rounded up). Audit reconstructs every robot impulse from CSV. 24 tests passed. Next verify other seeds and sensitivity to ankle inertia and width.

## Five-section history

- Replay with `py -3.15 scripts/run_isaac.py scripts/crowd.py --replay results/crowd/crowd50`. Recompute with `py -3.15 scripts/run_isaac.py scripts/crowd.py --robots 50 --gui`. Five sections now default to 5 s for both counts. Ten rows at 1.6 m pitch, five lanes at 1.35 m spacing. Same bridge and force feedback.
- Historical 3 s seed 42 passed in .kit/crowd50.log, 335.948 s headless Kit time plus 42.070 s viewer Kit time. 142 frames in 3.015 s. 50 upright, 1.62-1.98 m travel, section peaks 10.31-19.12 mm, maximum momentum residual 0.0002771 N s. Independent audit passed for all 100 feet. All 151 pose samples contain 2,300 links.
- Five-second 50-robot trials failed the unchanged momentum check. See results/crowd/fifty (original layout, step 1959) and fiftyB (shifted -0.2 m, step 1571). New 32/8 solver with added ankle inertia passed the original layout in results/crowd/fiftyMotor at 5 s (0.000346 N s). The shorter default was removed. The following five-walker results remain separate.

## Verified state

- Environment: Windows 11 build 26300, Ryzen 7 260 (8C/16T), 32 GB RAM, RTX 5070 Laptop 8 GB, driver 621.47. Isaac Sim 6.2.0-rc.14 at `C:/isaacsim`; vendor Python 3.12.14. Shared Pixi install is incomplete; use `py -3.15 scripts/run_isaac.py ...` for simulations and cached `.pixi/offline` for analysis. Do not source `env.ps1`.
- Five-walker segmented experiment: `scripts/crowd.py` runs five Unitree G1 policies at 500 Hz on five 4 m x 7.5 m x 0.2 m sections spanning 20 m. Each 2,000 kg support has 1 Hz and 1% damping; neighbors share the same spring and viscous coefficient (coupling ratio 1.0). Force routing is one 2 ms step delayed; contact registers both feet across all five sections, including seam splits.
- Seed 42 (`results/crowd/five/`, duplicated byte-for-byte in `results/crowd/timed/`, `results/crowd/shot4/`, `results/crowd/run/` and `results/crowd/run-20270102-020401/`): 5 s after 0.5 s warmup. `results/crowd/run` and `run-20270102-020401` are successful runs of the exact documented command after fixing launcher output mirroring and automatic fresh-output selection. All five robots stayed upright; travel 2.916-3.323 m; minimum pelvis height 0.725-0.745 m. Peak section displacement 1.10-2.92 mm. Worst per-step lateral momentum residual 0.000204 N s (threshold 0.001). Deck target tracking error 1.16e-10 m.
- Seeded walkers (seed 42): mass 32.85-35.17 kg, mass scale 0.959-1.027, stride scale 0.965-1.038, period 0.790-0.829 s, speed command 0.478-0.534 m/s. Seed changes every draw.
- `scripts/audit_crowd.py results/crowd/five` passes: 2,500 rows, load-sign and support matching, all ten feet loaded, each foot contacting 1-2 sections, median absolute lateral ankle speed relative to the loaded section 0.0206 m/s. `results/crowd/smallkick` (1 s, kick 0.005 m/s) also passes (500 rows, residual 4.9e-5 N s, relative speed 0.00318 m/s).
- Offline checks: ruff clean; 24 tests pass, including `tests/test_segments.py` and `tests/test_playback.py` (fake stage/viewer only).
- The 1 s, 0.02 m/s kick regression now passes in results/crowd/kickMotor (7.13e-5 N s). Original TGS 32/1 oversped g4 right ankle roll at step 404. Raising only its cap for step 405 in a diagnostic removed the jump. Production uses TGS 32/8, 0.005 kg m? extra armature per ankle pitch/roll, original joint limits and unchanged momentum tolerance.
- Single-walker GUI viewer works: default 960x540 denoised path tracing, playback of recorded poses; earlier evidence `results/platform/play5` (239 frames in 5.02 s, identical CSV). `--quality` gives 1280x720 at four samples. First shader compile took minutes. Interactive `--hold` close remains untested.
- Previous platform and reduced-order results stand: passive G1 contact checks, 132-row design sweep (no crowd simulation), reduced free-decay/harmonic/synthetic checks. See `results/platform`, `results/design`, `results/reduced`. Do not interpret these as validated human factors.

## Five-robot GUI playback

- `py -3.15 scripts/run_isaac.py scripts/crowd.py --replay results/crowd/record5` replays the local seed-42 recording. Add `--hold` for a static final frame (manual close untested). The diagnostic run showed motion in all five walkers, 230 frames in 5.015 s, status 0. See `.kit/verify5.log`, `.kit/verify5_35.png` and `.kit/verify5_165.png`.
- Verified `py -3.15 scripts/run_isaac.py scripts/crowd.py --gui --seconds 5` with output in `results/crowd/coupled5`, 241 frames in 5.017 s, exit 0, audited CSV identical to baseline. See `.kit/coupled5.log`.
- `--gui` computes in a separate headless child before opening the viewer. `--record` saves poses without opening a window. Only recorded runs contain `poses.npz`. The 2,500-row record5 CSV matched the headless baseline exactly.
- Keep the visual-only G1 variant and point instancer. Directly changing all 230 link transforms crashed or stalled even in a fresh viewer. The source parent sits below the deck to remove stray geometry. These changes affect rendering only. Kit reports NGX and Fabric diagnostics even on successful playback.

## Architecture and entry points

- `bridge_experiment/bridge.py`: single-mode implicit midpoint support (`Mode`).
- `bridge_experiment/segments.py`: five-section coupled lateral solver (`Segments`) and seeded walker parameters (`walkers`).
- `scripts/gait.py`: Unitree `motion.pt` adapter on CPU, with speed, period and stride-scale controls.
- `scripts/crowd.py`: scene build, per-robot mass/inertia scaling, contact tensor sensors, load routing, CSV/JSON checks, optional recording and GUI replay.
- `scripts/audit_crowd.py`: independent replay audit of saved traces (loads, support, deck tracking, momentum residual).
- `scripts/playback.py`: timed playback of single-robot transforms or batched crowd instance poses.
- `scripts/simulate.py`: single-walker and passive-platform experiments.
- `scripts/native.py`: SimulationApp launch settings, denoised path-traced GUI, lights and camera framing.
- `scripts/run_isaac.py`: vendor-runtime launcher; `--log FILE` captures all output and preserves exit code.
- Tests: `tests/test_segments.py`, `tests/test_playback.py`, `tests/test_research.py`, `tests/test_launcher.py`.

## Commands to run the latest non-broken progress

```powershell
# verified: headless five-walker run (log overwritten and echoed; nonempty --out gets a timestamped sibling)
py -3.15 scripts/run_isaac.py --log .kit/crowd-run.log scripts/crowd.py --seconds 5 --out results/crowd/run

# verified: passing nonzero kick example (1 s)
py -3.15 scripts/run_isaac.py --log .kit/kick-small-new.log scripts/crowd.py --seconds 1 --kick 0.005 --out results/crowd/smallkick-new

# verified: audit saved traces and run offline checks
$env:PATH="$PWD/.pixi/offline;$PWD/.pixi/offline/Scripts;$PWD/.pixi/offline/Library/bin;$env:PATH"
$env:PYTHONNOUSERSITE="1"
$env:PYTEST_ADDOPTS="-p no:cacheprovider"
.pixi/offline/python.exe scripts/audit_crowd.py results/crowd/five
.pixi/offline/python.exe scripts/audit_crowd.py results/crowd/smallkick
.pixi/offline/python.exe -m pytest tests -q
.pixi/offline/Scripts/ruff.exe check .
```

Single-robot viewer (verified path, separate from crowd playback):

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --walk --gui --hold --seconds 5
```

Historical default before solver changes: `CROWD_STATUS 0`, 2,500 rows, `max_momentum_error_y_ns` 2.037e-4, `max_target_error_m` 1.16e-10, CSV hash matching `results/crowd/five/crowd.csv` (`A37FA77E...E042E`). Confirmed on `results/crowd/run` after the launcher/log fix. Failed trials remain failed: `results/crowd/trial1`, `kick`, `kick-repeat`.

## Decisions and alternatives

- Sections translate only in lateral Y with individual supports plus neighbor springs/dampers; no torsion, bending or vertical dynamics. This is a reduced-order structural representation coupled to full articulated G1 physics.
- Contact is measured with tensor contact reports for ankle links against all five or ten kinematic section colliders. Load on each section is the negative summed lateral force on feet; the next bridge step uses that load. Per-robot momentum residuals are checks, not corrections.
- Robot variation scales all link masses and inertias together (0.95-1.05), sagittal joint excursions (0.96-1.04, leaving roll/yaw intact), period (0.76-0.84 s) and speed command (0.46-0.54 m/s). Actual stride and cadence emerge from closed-loop contact/balance.
- Validation rejects a trace if momentum residual exceeds 0.001 N s, deck target error exceeds 1e-5 m, nonfinite values appear, or any pelvis drops below 0.5 m / mean support is nonpositive.

## Open issues and next steps

1. Check interactive close with `--hold` and compare rendering across drivers.
2. Recheck the seed-42 kick regression after changes to PhysX or the G1 asset.
3. Extend five-walker runs to multiple seeds and longer durations (watch walk-off, falls and contact errors); report seed-level pass/fail rates.
4. If structural fidelity matters, add bending/torsion or more modes and compare against the rigid-section model before drawing crowd-threshold conclusions.
