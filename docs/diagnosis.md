# G1 throughput and contact validation on 29 December 2026

**Per-step USD writeback dominated the measured slowdown.** With 49 passive G1s, CPU stepping averaged 11.1 ms per step without USD output, 559.9 ms with poses and velocities written to USD, and 757.6 ms with an additional headless viewport update. These medians come from a matched two-trial comparison. Reserve USD snapshots for visualization or inspection and use measured tensor state for analysis. Benchmark the required logging workload separately before an experiment.

The reported GUI rates of roughly 50, 20 and 0.5 FPS came from the user. This project reproduced a severe scaling loss in a standalone scene. The original GUI configuration, frame scheduling, sensors and number of physics substeps per frame remain unknown. None of the numbers below are GUI FPS.

## Environment and asset

Windows 11 26H2 build 26300, Ryzen 7 260 with 8 cores and 16 logical processors, 32,045 MiB RAM, RTX 5070 Laptop with 8,151 MiB VRAM, driver 621.47. Isaac Sim `6.2.0-rc.14+release.52805.02189a84.gl` at `C:\isaacsim` uses Python 3.12.14 and PhysX extension 110.4.4. See [doctor](../results/diagnostics/doctor.md) and [checker](../results/diagnostics/checker.txt). The checker accepted the driver and GPU but failed the 10 GB VRAM criterion. Its D3D12 output also listed an AMD-only compatibility path. The standalone Python application selected RTX via Vulkan. The small working sets below do not certify general compatibility.

Two earlier GUI launches recorded CPU-only PhysX, including one CUDA error 100. The 28 December 12:47:49 local G1 log instead recorded CUDA device selection and no out-of-memory match. Registration of the Fabric extension alone cannot establish active writeback. The GUI settings contain GPU override -1. NVAPI, NGX, user-directory, cache and muted USD diagnostic warnings occurred during standalone runs. A launch warning alone does not identify the dominant timed cost.

The GUI log referenced [NVIDIA's Isaac 6.2 Unitree G1](https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/Isaac/Robots/Unitree/G1/g1.usd). The local copy has 15 layers totaling 68,284,533 bytes, including both three-finger hands. The root ETag is `fab5715476467aee3b67a3b42257ecba`. The default variant is `SimplifiedPhysX` with 43 DOFs, self-collision disabled and 32 position / 1 velocity iterations. No policy or joint commands were applied. Stage changes were confined to fresh anonymous scenes. Three-metre spacing, unique paths and tensor articulation counts were checked. Robots started at z = 0.805 m above a 60 × 60 × 0.2 m fixed box with its top at zero. Contact materials use the supplied asset and PhysX defaults. Gravity is 9.81 m/s².

## Throughput

The baseline uses TGS, 120 Hz, 30 excluded warm-up steps, 120 measured steps and three independent scene initializations per case. Each call to `simulate` is paired with a blocking `fetch_results`. The CPU path uses MBP and NumPy, the GPU path uses GPU broadphase and Warp. The whole backend pipeline changes together. Comparisons cannot isolate solver arithmetic from transfer or dispatch. The 100-unit check followed the lower counts.

|Passive G1s|CPU steps/s|GPU steps/s|CPU RTF|GPU RTF|
|---:|---:|---:|---:|---:|
|0|2883.89|1132.90|24.03|9.44|
|1|831.43|111.47|6.93|0.93|
|4|312.16|105.82|2.60|0.88|
|16|104.22|103.27|0.87|0.86|
|49|87.26|102.46|0.73|0.85|
|100|74.22|108.21|0.62|0.90|

At 49 units, rigid cubes reached 2,248 CPU and 231 GPU steps/s. G1 p95 latencies were 13.11 ms CPU and 10.83 ms GPU. End-of-trial VRAM medians were 1,317 and 1,425 MiB. The GPU results at 49 and 100 overlap in trial range. No speedup with increased population can be inferred.

The CPU comparison below uses 12 warm-up and 36 timed steps at 120 Hz. The 240 Hz run doubles both counts to preserve simulated time. Reported values are medians over two trials. The render condition adds one `app.update()` after each physics fetch with viewport updates enabled at a requested 640 × 480. It includes Kit work and asynchronous graphics effects. Per-step split timings isolate the blocking physics and output path from the additional update call. The [full table](../results/evidence.md) includes per-case ranges. These short fixed-order trials do not estimate long-run thermal variation. Per-core CPU is sampled over the timed interval. NVIDIA utilization and memory are snapshots immediately after timing and can miss short activity.

|49 G1 CPU case|Steps/s|Interpretation|
|---|---:|---|
|No output|90.14|Reference for this comparison|
|USD pose and velocity|1.79|About 50 times slower|
|USD plus viewport|1.32|Additional update cost|
|Fabric update|90.15|Interface explicitly called, visual equivalence untested|
|No deck|101.33|Free fall, a different physical trajectory|
|Self-collision enabled|96.54|Short static pose, little internal contact expected|
|8 position iterations|160.44|Changed solver accuracy, excluded from defaults|
|Full PhysX variant|89.16|Asset variant may change multiple properties|
|240 Hz|91.27|RTF fell to 0.38|

A separate 24-step, two-trial check yielded 3.13 steps/s writing poses alone at 49 units, and 1.37 with velocity writeback and viewport updates. The direct GPU pipeline initially left stale USD poses. The corrected output path enables readback and verifies a pelvis transform against tensor state. Host-visible tensors can report ordinal -1 with GPU dynamics. The new checks also inspect actual PhysX solver heap allocation. See [readback checks](../results/bench/readback/summary.csv). No contact-fidelity change was selected.

The matched [GPU output check](../results/bench/gpu-output/summary.csv) measured 110.48 steps/s with no output, 1.82 with USD, 1.35 with USD plus viewport and 101.09 with the Fabric update. PhysX reported 23,203,212 solver bytes in each 49-G1 GPU case. Both CPU and GPU therefore suffered a similar loss with USD output. The snapshot during the GPU USD-only trials was 0% utilization despite a verified GPU solver allocation. This reproduces the misleading utilization pattern.

## Structural and contact evidence

For the 10,000 kg, 1 Hz, 1% damped mode, the measured free envelope slope was −0.0628303 s⁻¹ and the inferred damping ratio 0.00999976. Maximum work-balance residual across three 20 s validation runs at 240 Hz was 2.12 × 10⁻¹² J or less. With a synthetic gain of 1,600 N s/m the envelope rose at 0.0171648 s⁻¹, consistent with the gain exceeding the specified viscous coefficient. This is a sign and integration check. It supplies no evidence about human behavior. The separate 0.8 Hz sinusoid is a forced response.

The G1 contact test uses one 34.2363 kg passive articulation on a kinematic box, CPU TGS and no rendering updates. Each two-second trace records ankle-roll links filtered to the deck. Normal and friction matrices are evaluated with the actual dt. The whole-body momentum comparison uses all link masses and velocities, with gravity included. The initial one-step warm-up left an impact at 0.046–0.058 s in the records. A second series held the deck still for 0.5 s before measuring. At 480 Hz the coupled peak dropped from 120.87 to 31.97 N. Stationary runs still have instantaneous lateral reactions. A contact peak alone cannot diagnose adaptation.

Prescribed motion is `y = 0.005 (1 − cos(2πt))` m. Across both series the maximum surface velocity error against the discrete target was below 3.8 × 10⁻⁷ m/s, with lateral impulse discrepancy below 3 × 10⁻⁵ N s. For coupling, initial modal velocity is 0.02 m/s and displacement is zero. After settling, deck work at 120, 240 and 480 Hz was −0.01031, −0.01409 and −0.01763 J. The corresponding energy residuals were −0.00307, −0.00121 and −0.00046 J. The lag residual shrank while work still changed by about 25% from 240 to 480 Hz. Require convergence of the intended observable before using it to infer damping or scaling to a moving crowd. The kinematic work calculation excludes slip losses and internal actuation.

A further 960 / 1,920 Hz check with the same 0.5 s settling time gave prescribed work of −0.002481 / −0.002483 J, but coupled work of −0.01866 / −0.01657 J. This roughly 11% change and rising stationary RMS reactions (6.43 / 10.82 N) argue against treating smaller timesteps alone as a cure. The maximum velocity discrepancy remained below 1.8 × 10⁻⁶ m/s. Raw force peaks are especially sensitive to impact duration and contact numerics. A separate study of impulse, band-limited force and coupling delay is needed.

No compatible licensed G1 walking checkpoint was identified in the installed policy examples. A future isolated training runtime could target Isaac Lab 3.0, Sim 6.2, Python 3.12 and PyTorch 2.11 with CUDA 13.0 per the [official release notes](https://isaac-sim.github.io/IsaacLab/main/source/refs/release_notes.html). Exact compatibility with this release candidate remains unverified. No Lab components were installed.


