# Usage Guide

Last updated: 2027-01-02

Open PowerShell in the project root (`bridge_experiment`). Do not source `env.ps1`. Use `py -3.15` for simulator commands on this machine because the normal Pixi environment is not fully installed. `configs/local.json` already points to `C:/isaacsim` and `.kit/G1/g1.usd`.

## Run 50 G1s on ten coupled sections

```powershell
# Watch the local recording
py -3.15 scripts/run_isaac.py scripts/crowd.py --replay results/crowd/span10 --hold

# Simulate ten seconds, save the poses and open the viewer
py -3.15 scripts/run_isaac.py scripts/crowd.py --robots 50 --segments 10 --gui --hold

# Compute without a window
py -3.15 scripts/run_isaac.py scripts/crowd.py --robots 50 --segments 10 --record --out results/crowd/new50
```

The ten 4 m sections span 40 m. The deck is 15 m wide to allow for lateral drift. The illustrative mass and stiffness per section stay unchanged. Ten rows start at X = -18.8 through 12.7 m with 3.5 m row spacing and 2.4 m lane spacing. The group walks along the span. Individual robots only cover part of it. Each section has its own lateral support and couples to its neighbors through springs and dampers. The camera and section count come from the recording.

Ten sections default to ten seconds. Omit `--segments 10` for the original five-section deck with 7.5 m width, 1.35 m lane spacing, 1.6 m row spacing, five seconds for either robot count. Override with `--seconds` while allowing space to stop before the edge. Replay older recordings with `--replay results/crowd/crowd50`. Use the printed `OUTPUT_DIR` for new runs. The CPU simulation finishes before playback begins.

### Momentum validation

Crowd runs use TGS with 32 position and eight velocity iterations. With one velocity iteration a joint could exceed its speed limit, followed by a clamp that changed momentum. The model adds 0.005 kg m? of reflected motor inertia to each ankle pitch and roll joint to reduce rapid changes in joint speed. This is an illustrative assumption, uncalibrated against G1 hardware. The simulator logs the first overspeed above 100.1% and stores each robot's peak speed ratio. The original joint speed limits and 0.001 N s momentum tolerance remain in force. The offline audit integrates the measured foot forces and compares the result with each robot's saved lateral momentum change at every step. Earlier traces only contain residuals. Failed checks preserve CSV and JSON for diagnosis.

## Run five G1s on a sliding bridge

To **watch five walkers**, use one of these commands from the project root.

```powershell
# Replay the saved five-second run directly, then keep the window open
py -3.15 scripts/run_isaac.py scripts/crowd.py --replay results/crowd/record5 --hold

# Compute a new coupled run and then open the viewer automatically
py -3.15 scripts/run_isaac.py scripts/crowd.py --gui --seconds 5
```

The first command requires the local recording. If it is missing, use the second command. With `--gui`, the terminal shows the headless calculation first. Wait for the second Isaac Sim startup and `Walking...`. Playback lasts about five seconds. Add `--hold` to keep the final frame until you close the window. The viewer uses measured poses at 50 Hz, with real-scale lateral offsets of only a few millimeters. It can skip samples to keep pace. The physics solver runs at 500 Hz.

For **headless** operation use the command below. Add `--record` to save `poses.npz` for later use with `--replay <OUTPUT_DIR>`. Older CSV-only runs lack the link poses required for replay.

The log file is overwritten and also shown in the terminal. The run uses `--out` if it is new or empty; if that directory already contains results, a fresh sibling such as `results/crowd/run-20270102-020401` is created and printed as `OUTPUT_DIR`. Previous traces are never overwritten:

```powershell
py -3.15 scripts/run_isaac.py --log .kit/crowd-run.log scripts/crowd.py --seconds 5 --out results/crowd/run
```

Watch for `OUTPUT_DIR`, `Measured seconds 5`, and `CROWD_STATUS 0`. A GUI run also prints a playback frame count and a second status for the viewer.

- The 20 m by 7.5 m deck has five alternating-color sections. All move sideways along Y. Each section is supported by its own spring and damper and connected to its neighbors. Millimeter motion can be difficult to see.
- Each G1 has its own controller. Seed 42 repeats the same five draws. Add `--seed 43` to sample another group. Link mass and inertia vary together by up to 5%. Sagittal leg commands vary by up to 4%, gait periods span 0.76 to 0.84 s, and speed commands span 0.46 to 0.54 m/s. Actual stride length and cadence emerge from contact and balance.
- The deck begins at rest. Add `--kick 0.005` for a small initial sideways velocity in m/s over one second. Stance feet can ride or slip on the surface through friction. Both feet can load different sections at once. Their opposite forces drive the next 2 ms bridge step. The seed-42 regression `--kick 0.02 --seconds 1` passes with eight velocity iterations.
- Each run creates `results/crowd/<timestamp>/crowd.json` with parameters, travel and motion peaks, plus `crowd.csv` with one row per step. Section indices run from 0 to 4 along X. For example, `g0_left_deck1_y_n` acts on robot 0's left foot from section 1. `deck1_load_y_n` is the opposite sum across all feet. `deck1_y_m` is measured lateral displacement.
- Check for `CROWD_STATUS 0` after exit. A failed contact check leaves the trace for diagnosis. Use short runs for large kicks because robots can walk off the end. Different seeds can produce falls or contact errors.

To audit a saved trace with the local analysis Python, replace the example path with the desired run folder.

```powershell
$env:PATH="$PWD/.pixi/offline;$PWD/.pixi/offline/Library/bin;$env:PATH"
.pixi/offline/python.exe scripts/audit_crowd.py results/crowd/five
```

## Watch one G1 walk on the coupled bridge

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --walk --gui --hold --seconds 5
```

Restart any already-open viewer. The first launch with denoised path tracing can take about five minutes while shaders compile. The robot initially stands still while physics is computed. Playback starts automatically after that. Leave the timeline alone. Close the window after GUI_HOLD.

The default viewer uses denoised 960 x 540 playback. It draws recorded poses at up to 50 Hz and skips late display frames. All physics rows are retained. Add `--live` to watch the solver as it runs, `--quality` for 1280 x 720 with four samples per pixel, or both for the previous viewer. The camera covers this short walk.

To save diagnostics, use a fresh filename and check the exit code after the run finishes.

```powershell
py -3.15 scripts/run_isaac.py --log .kit/walk-test.log scripts/simulate.py --walk --gui --seconds 5
$LASTEXITCODE
```

The log receives all simulator messages. Look for exit code 0 and `PLATFORM_STATUS 0`. Windows PowerShell can show a false failure with `*>` when Kit prints warnings. The launcher refuses to overwrite an existing log.

For an instant schematic replay of the recorded run, open [coupled-500.html](results/platform/gait-demo/coupled-500.html) in your browser. Use Pause and drag the slider to inspect a step. Each walking run saves its own HTML, CSV and JSON under results/platform/&lt;timestamp&gt;/. Omit both --gui and --hold to generate these without a window.

The 20 m by 2.4 m deck moves sideways as one piece. It starts at 0.02 m/s, then each step uses the previous foot reaction. Peak motion was only 3.07 mm in the five-second test. Read the replay numbers for small movements. To tune the bridge, append `--frequency-hz 1 --mass-kg 10000 --damping-ratio 0.01` and change those defaults. The physics rate is 500 Hz. Walking begins during the 0.5 s fixed-deck warmup.

The [Unitree policy](https://github.com/unitreerobotics/unitree_rl_gym/tree/main/deploy/pre_train/g1) is installed locally. After clearing the cache run `py -3.15 scripts/install_gait.py` to restore it and the BSD license. The local G1 USD must also be present.

## 1. Passive platform examples

Run the short prescribed-deck example:

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --gui --hold --hz 120 --modes prescribed --seconds 3
```

What happens:
- An Isaac Sim window opens after about 30-40 seconds.
- A passive Unitree G1 stands on the kinematic deck; the deck moves laterally by 5 mm.
- `--hold` keeps the final frame visible until you close the window.
- Results are saved to `results/platform/<timestamp>/` as CSV and JSON.

Run the full default set (stationary, prescribed, coupled at 120 and 240 Hz):

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --gui --hold
```

The full set computes and plays each trace in sequence. If Pixi is installed later, `pixi run view` runs the full set with `--gui --hold`.

Startup prints NVAPI/NGX, C++ runtime and USD diagnostics warnings on this laptop. They were non-fatal; the runs still exited with `PLATFORM_STATUS 0`. Close the window during a run to stop it.

## 2. Progress

Done and verified:
- Unitree G1 walked 3.04 m on a fixed deck and 3.07 m on the coupled deck in five measured seconds. Alternating support verified. RTX 5070 rendering verified in [early](.kit/walk32.png) and [late](.kit/walk110.png) viewport captures. The updated [denoised view](.kit/pt422.png) removes the visible grain.
- Native Isaac Sim 6.2.0-rc.14 setup with vendor Python 3.12.14 and the 6.2 G1 asset (15 layers).
- Headless benchmark for 0-100 passive G1s; 49 G1s reached 87.26 CPU / 102.46 GPU steps/s without output, but only 1.32 / 1.35 steps/s with USD writeback and viewport updates. That writeback cost is the main slowdown.
- Passive G1 platform contact test (`scripts/simulate.py`) for stationary, prescribed and coupled deck motion, with momentum and surface-motion checks. These passive examples omit --walk.
- Reduced-order bridge model with validated free decay, harmonic forcing and synthetic growth cases; 132-row replicated Sobol design generated (design only, no crowd simulation).
- Non-headless viewer (`--gui`, `--hold`) added, documented in `README.md`, and smoke-tested for stationary and prescribed modes at 120 Hz.
- Python lint passes, 18 tests pass, and the campaign audit passes on the existing 144 timing trials and 24 contact traces.
- Five G1s with seeded mass, stride, period and speed variation walk 2.92-3.32 m in five seconds on five laterally coupled 4 m x 7.5 m sections. Peak section motion is 1.1-2.9 mm and the worst per-step lateral momentum residual is 0.000204 N s. Independent replay and trace audits pass. Evidence: `results/crowd/five/`, `results/crowd/timed/` and `results/crowd/smallkick/`.
- A 3 s prescribed GUI run with 0.5 s settling completed and passed validation; output is in `results/platform/20261229-172300/`.

Not done / next:
- Complete `pixi install --locked` in a normal writable shell and rerun the Pixi tasks.
- Quantify stationary force noise and make coupled work/impulse converge under timestep and solver changes (work changed about 11% between 960 and 1,920 Hz).
- Extend the five-second walking checks to longer trials and validate speed tracking before crowd experiments. Repeat the kick regression when changing solver settings.
- Full default GUI run and interactive window-close behavior were not automated; `benchmark.py` remains headless.

## 3. Other useful commands

Headless platform test:

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --hz 120 --settle 0.5 --out results/platform/my-run
```

Headless benchmark (`--out` must be a new folder each run):

```powershell
py -3.15 scripts/run_isaac.py scripts/benchmark.py --counts 0 1 --trials 2 --out results/bench/my-run
```

Structural model, design sweep and analysis (offline fallback Python):

```powershell
.pixi\offline\python.exe -m bridge_experiment.reduced --config configs/reduced.json
.pixi\offline\python.exe -m bridge_experiment.sweep --config configs/design.json
.pixi\offline\python.exe -m bridge_experiment.analysis results/bench/baseline/summary.csv
```

Tests, lint and campaign audit:

```powershell
$env:PATH="$PWD\.pixi\offline;$PWD\.pixi\offline\Scripts;$PWD\.pixi\offline\Library\bin;$env:PATH"
$env:PYTHONNOUSERSITE="1"
$env:PYTEST_ADDOPTS="-p no:cacheprovider"
.\.pixi\offline\Scripts\ruff.exe check .
.pixi\offline\python.exe -m pytest tests
.pixi\offline\python.exe scripts\audit.py
```

## 4. Details

- `README.md` - full command reference and environment notes.
- `docs/ai/HANDOFF.md` - current verified state, blockers and next milestones.
- `docs/ai/INDEX.md` - session history with links.
- `docs/diagnosis.md` - measured performance and contact limits.
- `results/evidence.md` - generated campaign tables.
- `scripts/native.py` - window size, lights and camera (`light_and_frame` eye/target) if framing needs changes.
