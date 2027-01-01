# Session index

|Date (Asia/Shanghai)|Task|Status|Log|Outcome|
|---|---|---|---|---|
|2026-12-29|Native Isaac diagnosis and first footbridge prototypes|Partial|[Session](sessions/2026-12-29-161311-bootstrap.md)|USD writeback reproduced the slowdown. Passive contact and modal checks ran. Locked Pixi installation and walking validation remain open.|
|2026-12-29|Non-headless Isaac Sim viewer for platform test|Completed|[Session](sessions/2026-12-29-171631-gui-viewer.md)|`simulate.py --gui` opens the Isaac Sim window with camera/lights and USD pose updates; stationary and prescribed GUI smoke runs passed.|
|2026-12-29|Root usage guide with current progress|Completed|[Session](sessions/2026-12-29-172807-usage-guide.md)|Added `USAGE.md` with viewer command, progress summary, other commands and document links.|
|2027-01-01|Unitree G1 coupled walking|Completed with GPU caveat|[Session](sessions/2027-01-01-225749-gait.md)|3.07 m in 5 s, offline replay and GUI export verified. Desktop rendering unverified.|
|2027-01-01|GPU viewer retry|Completed|[Session](sessions/2027-01-01-231048-gpu.md)|Two RTX viewport captures verified walking. Shell returned 1 despite identical physics and platform status 0.|
|2027-01-01|Viewer quality and logging|Completed|[Session](sessions/2027-01-01-234755-render.md)|Denoised viewport, matching physics, direct logging and 14 passing tests.|
|2027-01-02|Timed viewer|Completed|[Session](sessions/2027-01-02-001214-viewer.md)|239 frames in 5.019 s after computation, identical CSV.|
|2027-01-02|Five walkers on sliding bridge sections|Partial|[Session](sessions/2027-01-02-005429-segments.md)|Five seeded G1s walk 2.92-3.32 m on five laterally coupled 4 m x 7.5 m sections; headless audits pass (worst residual 2.0e-4 N s), 18 tests pass. 0.02 m/s kick fails contact audit. Five-robot GUI playback is broken/unverified (latest direct-write attempt unrun); verified workflow is headless.|
|2027-01-02|Five-walker GUI replay|Completed|[Session](sessions/2027-01-02-021516-crowd-view.md)|Point instancing restored motion. Full GUI run showed 241 frames in 5.017 s, exit 0, identical physics CSV.|
|2027-01-02|50 walkers on coupled deck|Completed|[Session](sessions/2027-01-02-023136-fifty.md)|Three-second seed-42 run passed all 100 foot checks and rendered 142 frames. Both five-second trials failed momentum checks.|
|2027-01-02|Momentum and ten sections|Completed|[Session](sessions/2027-01-02-032145-ten.md)|Seed 42 passed 10 s, 50 walkers, all 10 sections, 0.0004184 N s peak residual. Original five-second regression and GUI passed.|
|2027-01-02|Restore ten-section experiment|Completed|[Session](sessions/2027-01-02-042055-restore.md)|12 files recovered from be0ff11, 24 tests and span10 audit passed.|
