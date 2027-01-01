# Codex task: bootstrap and diagnose the footbridge research project

Work in the current project directory on my Windows laptop. Use the supplied
pixi.toml as the starting point. Set up the actual repository, run the tests
and diagnostics, and implement the initial research prototypes. Do not merely
give instructions or stop after writing a plan.

## Research objective

Investigate which structural, crowd, and individual walking-behavior factors
initiate or amplify pedestrian-induced lateral footbridge instability. Do not
assume synchronization is the cause. It may emerge as a consequence or
amplifier, or instability may occur without synchronization.

The model should eventually couple a modal bridge solver to articulated
bipedal humanoids (initially Unitree G1) in NVIDIA Isaac Sim. Study nine
factors: lateral natural frequency, damping ratio, modal mass, crowd occupancy
(with fixed geometry and measured density), walker mass distribution, mean
walking speed, stride-frequency dispersion, phase-adaptation strength, and
balance/foot-placement response. Preserve the ability to investigate
interactions and distinguish gait entrainment from balance-related negative
damping.

## 1. Environment and safety

- Start with native Windows and my existing Isaac Sim installation. Do not
  migrate to WSL, reinstall Isaac Sim, upgrade drivers, or install system
  CUDA without asking. Detect actual installed version, driver, hardware,
  and install path; I may need to provide the location.
- Use Pixi for the independent analysis/development environment. Run
  pixi install, resolve legitimate dependency issues and commit pixi.lock
  if this is a Git repository. Do not add RoboStack/ROS/MoveIt unless we
  actually need them. No ROS messaging is required for the initial simulator.
- Keep the existing Isaac Sim runtime separate: use its supported native
  Python launcher (python.bat for a Windows binary installation, python.sh
  for a Linux binary installation; detect alternative installations).
  Do not use Pixi's Python to import Omniverse unless that integration is
  explicitly validated. Do not inherit Pixi-specific Python/Conda/DLL paths
  into the simulator subprocess. Preserve required system paths and the
  simulator's own environment; handle path spaces and propagate exit codes.
- Create an optional ignored local configuration for ISAACSIM_ROOT and the
  G1 asset path. Document how to set them. Do not hardcode my username or
  assume the G1 USD is present. Resolve the official asset or existing local
  reference with version/asset provenance.
- If Isaac Lab is beneficial, propose a compatible Sim/Lab/Python/Torch
  combination based on the installed version and official source docs.
  Keep it an optional separately validated runtime; do not install it
  before confirming the Sim-only baseline. Do not silently replace my
  existing installation or make global machine changes.
- Keep original scenes and assets unchanged. Use temporary copies and
  project-scoped changes. Ask before any consequential changes, large
  downloads or paid compute. Do not collect unrelated personal files.

## 2. Diagnose first (blocking gate for scale-up)

Hardware reported: GeForce RTX 5070 Laptop GPU, 8151 MiB available VRAM.
Current Isaac Sim GUI test: 0 robots ~50 FPS, 1 G1 ~20 FPS, 49 G1 ~0.5 FPS.
CPU/GPU dynamics toggle did not help; GPU mode appeared slightly slower.
nvidia-smi showed ~50% GPU use without robots, ~28% with 1, and 0% with 49;
VRAM stayed around 2.0–2.2 GiB. These are application FPS/utilization
observations, not a measured physics throughput result.

Implement scripts/doctor.py to inspect the relevant system specs,
per-core CPU usage, RAM, GPU/driver, Isaac Sim version/path, relevant logs
and configuration. Identify GPU/PhysX warnings and actual backend. Write a
diagnostic report without assuming the cause. Run the official compatibility
checker if available and practical.

Implement a standalone genuine-headless benchmark in scripts/benchmark.py.
Compare 0, 1, 4, 16, 49 robots (scale to 100 only when feasible), identical
physics timestep and simulated duration, warm-up excluded, repeated trials.
Compare CPU/GPU dynamics, rendering off/on as appropriate, Fabric and USD
writeback, contact/no contact, self-collision and collision geometry,
solver iterations and physics dt one change at a time. Use an efficient
cloning/reference approach with correct independent robot articulations;
ensure unique prim paths/spawn positions and no accidental overlaps.
Also compare a simple rigid-body control scene. Record each setting and
actual applied backend.

Measure steps/s, simulated seconds / wall seconds (RTF), mean/p95 step
duration, GPU utilization/VRAM, per-core CPU, RAM, crashes and warnings.
Do not confuse rendering FPS with physics throughput. Log raw CSV/JSON and
a markdown diagnosis with evidence. Use the built-in profiler or equivalent
if utilization cannot isolate it. Do not lower contact fidelity silently;
check simulation behavior and convergence before accepting optimizations.

## 3. Create project scaffold

Create a clean Python package, not a ROS workspace:

bridge_experiment/
  pixi.toml
  pixi.lock
  pyproject.toml
  README.md
  AGENTS.md
  .gitignore
  configs/
  bridge_experiment/
    __init__.py
    bridge.py
    pedestrians.py
    coupling.py
    metrics.py
    reduced.py
    sweep.py
    analysis.py
  scripts/
    doctor.py
    run_isaac.py
    benchmark.py
    simulate.py
  tests/
  results/
  docs/

Use typed configuration, SI units, seeded randomness, consistent schemas,
CLI help, safe defaults, and clear logging. Keep all Isaac imports within
simulator-specific scripts after SimulationApp initialization. Keep the
scientific core importable/testable without Isaac. Exchange config/results
through files when using separate interpreters. Implement the Pixi task entry
points; if any phase is not yet implemented, make that explicit rather than
returning fake success. Document run commands, environment boundaries and
reproduction steps. Use git only if available and do not modify unrelated files.

## 4. Implement the first research prototypes

A. Reduced-order structural model:
   Start with M*qdd + 2*zeta*M*omega*qd + M*omega^2*q = Q, where
   omega = 2*pi*fn. Validate free decay, frequency, forced response,
   force sign, energy balance and timestep convergence. Add a synthetic
   velocity-dependent forcing benchmark, clearly marked as a validation
   load, not evidence of the human mechanism.
B. Isaac Sim walking/contact baseline:
   First make a simple flat-ground G1 example; load an appropriate existing
   locomotion policy only if licensed, available and compatible. Validate
   actual gait and foot-ground contact forces, including tangential friction.
   Do not assume a normal-only sensor reports the lateral force. Compare
   stationary and prescribed laterally oscillating platform responses.
   Distinguish unsupported controller internals from controllable gait phase,
   step width or balance gain. No fake gait or direct phase forcing.
C. Bidirectional coupling:
   Start with one laterally translating platform. Use modal equations and
   equal/opposite foot-deck contact reactions with an explicit sign convention.
   Verify prescribed surface velocities and energy transfer; avoid teleport
   artifacts. Later, add kinematic rigid segments with modal spatial shapes
   and test edge continuity, resolution and timestep convergence. Do not
   implement full soft-body FEM, vertical/torsional modes, or crowds before
   the simpler model passes validation.
D. Crowds and experiment design:
   Add randomized physical gait initialization, occupancy management, and
   reproducible seeds. Compare baseline, balance adaptation, phase adaptation
   and combined models only where the controller actually supports these.
   Do not insert synchronization as the default explanation. Scale gradually.
   Provide configurable sweeps over the nine factors. For Sobol first/total
   order use the correct N*(D+2) design and repeated seeds; separate critical
   occupancy from the inputs in its own threshold analysis. Start small.
   Use calibrated reduced-order models for large sweeps only after
   demonstrating what they reproduce and what they omit.

Outputs: peak/RMS lateral acceleration and displacement, modal amplitude
growth rate, effective damping and energy transfer, contact forces, gait
phase metrics, critical occupancy and fall/collision rates. Report uncertainty
and distinguish forced response from instability. Do not claim human-valid
results without independent biomechanics validation.

## 5. Execution and handoff

Work autonomously through the reproducible environment, diagnostic benchmark,
scaffold and reduced-order solver first. Run pixi run check-python,
pixi run test, pixi run lint and pixi run build when implemented. Run the
native simulator smoke tests and feasible benchmarks. Use measured evidence,
not theoretical GPU expectations. If simulator access is blocked, finish the
independent Python work, identify the exact blocker, and ask for the minimum
required action. Do not fabricate benchmark data, an installed policy or
completed tests. Preserve research accuracy over higher FPS.

At the end, provide a concise report: files created, detected environment,
commands run with outcomes, benchmark table, evidence-backed bottleneck
diagnosis, any modifications/assumptions, and the next concrete milestone.
