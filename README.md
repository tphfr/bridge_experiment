# Lateral footbridge experiments

This native Windows project separates a single-mode structural solver from Isaac Sim. The research question is which structural and walking factors initiate or amplify lateral motion. Gait entrainment, balance feedback and external forcing require separate evidence.

See [measured performance and contact limits](docs/diagnosis.md), [current handoff](docs/ai/HANDOFF.md) and [campaign tables](results/evidence.md). The local installation status and fallback are recorded in the handoff.

## Install and verify

Use PowerShell in this directory. Pixi 0.84.1 resolved the supplied Python 3.11 manifest for Windows and Linux. The lock contains only conda-forge packages. The existing `env.ps1` belongs to an earlier ROS setup. Leave it unsourced.

```powershell
$env:PIXI_CACHE_DIR = "$PWD\.pixi\cache"
$env:RATTLER_CACHE_DIR = $env:PIXI_CACHE_DIR
pixi install --locked
pixi run check-python
pixi run test
pixi run lint
pixi run build
pixi run doctor
```

The cache settings are optional when the normal cache is writable. No driver, system CUDA, ROS or Isaac Lab installation is needed for this workflow. The analysis wheel contains the package only. Run the CLI examples from the project root to find project configs.

## Native simulator

Copy `configs/local.example.json` to `configs/local.json` only if it does not already exist. Set `ISAACSIM_ROOT` to the directory with `python.bat` and `G1_USD` to a complete local G1 asset. Environment variables take precedence. Use forward slashes in JSON. The Windows helper `pixi run python scripts/cache_g1.py` matches the 15 required layers in the local Omniverse HTTPS cache against NVIDIA 6.2 S3 metadata and copies matching files to `.kit/G1`. It requires network access for HEAD requests. Missing layers cause a failure. The matching ETags identify the cached files and are not a signature. See [asset provenance](docs/diagnosis.md).

```powershell
pixi run doctor --checker
pixi run benchmark --help
pixi run benchmark --counts 0 1 --trials 2
pixi run benchmark --counts 0 1 4 16 49 --trials 3
pixi run benchmark --counts 1 49 --backends cpu --variants base usd render air self iterations full half_dt fabric --warmup 12 --steps 36 --trials 2
pixi run sim --hz 120 240 480 --settle 0.5
```

Without Pixi, `py -3.15 scripts/run_isaac.py scripts/benchmark.py --counts 0 1` runs the same launcher using only a standard-library parent. Substitute `scripts/simulate.py` for the platform test. The wrapper strips analysis Python, Conda and Pixi paths, preserves system paths, uses NVIDIA's native Python and returns the batch exit code. On this installation it selects the vendor Python executable through `PYTHONEXE` to avoid a launcher copy into the installation. Unless `--gui` is given, all Kit runs are headless, including `render`, which requests one viewport update per step. Linux launcher selection is untested. Only the Windows 6.2 asset schema and interfaces were exercised.

To save stdout and stderr together, pass `--log FILE` before the script name in `run_isaac.py`. The log file is overwritten if it already exists and its output is also mirrored to the terminal. The launcher preserves the vendor exit code.

For **50 walkers** on the same five sections, run `py -3.15 scripts/run_isaac.py scripts/crowd.py --robots 50 --gui`. The CPU calculation takes several minutes before the three-second replay opens. Five-second 50-robot trials failed the momentum audit. See [USAGE.md](USAGE.md) for recording and replay.

For the five-walker segmented experiment, run it headless after installing the same G1 policy: `py -3.15 scripts/run_isaac.py --log .kit/crowd-run.log scripts/crowd.py --seconds 5 --out results/crowd/run`. The log is overwritten and echoed to the terminal. `--out` is reused when new or empty; if it already has results, a fresh `run-<timestamp>` sibling is created and printed as `OUTPUT_DIR`. See [USAGE.md](USAGE.md) for seeded parameters, output and checks. The five 2,000 kg supports each use 1 Hz and 1% damping. Each adjacent pair has the same spring stiffness and viscous coefficient as one support. These are illustrative parameters. The implicit midpoint solve uses the previous step's local reaction on each section. Five-second seed-42 evidence is under `results/crowd/five/`; an independent audit passes, while a 0.02 m/s initial kick reproducibly fails the momentum check (use 0.005 m/s for a passing nonzero kick). Watch a new run with `py -3.15 scripts/run_isaac.py scripts/crowd.py --gui`. Physics finishes before the window opens. See [USAGE.md](USAGE.md) for replaying saved poses.

For the single-walker demo, see [USAGE.md](USAGE.md). Run `py -3.15 scripts/install_gait.py` once, then `py -3.15 scripts/run_isaac.py scripts/simulate.py --walk --gui --hold --seconds 5`. Walking defaults to coupled mode at 500 Hz with a 50 Hz policy and timed playback of 50 Hz pose samples.

To watch the passive platform test in a non-headless Isaac Sim window, add `--gui` to `simulate.py`:

```powershell
py -3.15 scripts/run_isaac.py scripts/simulate.py --gui --hold --hz 120 --modes prescribed --seconds 3
pixi run view
```

`--gui` opens an Isaac Sim window (960 x 540 by default) with lights and a viewport camera framed on the robot, computes the trace and then plays the recorded poses on a wall clock. Use `--live` for simultaneous physics and rendering or `--quality` for 720p at four samples per pixel. `--hold` keeps the final frame open until the window is closed. The full default all-mode run is much slower than headless because each trace is also played back; use the short `prescribed` example to inspect the scene. Output CSV/JSON files are still written under `results/platform`. `benchmark.py` is not GUI-enabled.

New runs use timestamped directories. Supply a fresh `--out` directory to name one. Benchmarks save `raw.jsonl` and `summary.csv` under `results/bench`. Each pair in `timings_s` contains elapsed seconds through blocking fetch and through the full step. CPU percentages are per logical processor. Keep console output alongside the data to investigate native warnings or a crash. A missing summary, an unmatched last-started case or a nonzero status requires inspection. Never combine a failed trial with valid measurements.

## Structural and design workflows

```powershell
pixi run reduced --config configs/reduced.json
pixi run sweep --config configs/design.json
pixi run analyze results/bench/baseline/summary.csv
pixi run python scripts/audit.py
```

The last two commands use this session's existing results. The audit checks the fixed campaign folders, and the analysis CLI accepts any benchmark summary. For exact run arguments see the [session log](docs/ai/sessions/2026-12-29-161311-bootstrap.md).

- `reduced` saves time histories and resolved JSON under `results/reduced`. The implicit midpoint integrator uses SI units, one lateral mode and unit displacement at the deck point. Free decay, harmonic forcing and a synthetic velocity gain are validation cases. Peak-envelope slopes in forced transients cannot establish instability. The damping estimate is suppressed for the harmonic case.
- `sim` records each foot's normal and friction vectors in world coordinates and the deck reaction. Positive lateral motion is +Y. The reaction on the deck is the negative sum of the measured forces on the feet. For the coupled case the previous interval's reaction drives the next midpoint step. The reported energy residual uses the new measured work, exposing the splitting error. Kinematic targets move the deck continuously across each physics step.
- `sweep` generates inputs only. The nine-factor pilot uses 4 scrambled Sobol base points, A then nine single-column replacements then B, and three matched seeds. This yields 132 design rows. Uniform occupancy uses inclusive integer bounds. Starts are candidates on a 2 m by 1.2 m grid, referenced to a deck corner. Walker mass and stride frequency use assumed means of 70 kg and 1 Hz. Speed, dimensionless gain placeholders and cycle fractions have no mapping to the passive G1. Physical initialization requires a compatible measured cycle including velocities and controller state. Nominal density is count divided by area. Realized occupancy must come from observed entry and exit data.
- For a future complete response CSV with `block,row,seed` plus an outcome column, run `pixi run analyze FILE --sobol COLUMN`. The estimator uses the matched seed mean and reports first and total indices. Use larger independent scrambles and uncertainty intervals before interpreting results. Use `pixi run analyze FILE --threshold` on a separate fixed-condition staircase with `seed,occupancy,unstable`. Define the binary endpoint independently of forced transients. The output preserves brackets, censoring and reversals per seed. Event rates require adjudicated counts and actual person-time.

The five-G1 experiment does not establish human parameters, synchronization mechanisms or validated crowd thresholds. It uses rigid translating sections without FEM. The diagnostic robot arrays have no pedestrian behavior.
