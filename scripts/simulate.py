"""G1 deck contact tests with optional Unitree walking control."""

import argparse
import csv
import json
import math
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

from benchmark import make_stage
from native import light_and_frame, start

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bridge_experiment.bridge import Mode
from bridge_experiment.coupling import reaction


def run(
    mode, hz, duration, bridge, settle, viewer=None, walk=False, replay=None, live=False
):
    import carb
    import numpy as np
    import omni.physx
    import omni.usd
    from omni.physics import tensors
    from pxr import PhysxSchema

    dt = 1 / hz
    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    settings = carb.settings.get_settings()
    buffered = viewer is not None and not live
    samples = []
    settings.set_bool("/physics/updateToUsd", viewer is not None and live)
    settings.set_bool("/physics/suppressReadback", False)
    make_stage(stage, 1, "g1", False, hz, "base", platform=True)

    if walk:
        from pxr import UsdGeom

        surface = UsdGeom.Cube.Get(stage, "/Deck")
        surface.GetPrim().GetAttribute("xformOp:scale").Set((20.0, 2.4, 0.2))
        surface.CreateDisplayColorAttr([(0.18, 0.24, 0.31)])
        # Visual edge paint inherits the moving cube's scale. No extra colliders.
        for side, y in enumerate((-0.46, 0.46)):
            stripe = UsdGeom.Cube.Define(stage, f"/Deck/Edge{side}")
            stripe.CreateSizeAttr(1.0)
            stripe.AddTranslateOp().Set((0.0, y, 0.505))
            stripe.AddScaleOp().Set((1.0, 0.022, 0.01))
            stripe.CreateDisplayColorAttr([(1.0, 0.65, 0.08)])

    def refresh(step=0):
        nonlocal last_update
        if buffered and step and time.perf_counter() - last_update < 0.5:
            return
        if not buffered and walk and step % max(1, hz // 25):
            return
        if viewer is None:
            return
        if not viewer.is_running():
            raise RuntimeError("Simulator window closed during the run")
        viewer.update()
        last_update = time.perf_counter()

    last_update = 0.0
    if viewer is not None:
        settings.set_bool("/physics/updateVelocitiesToUsd", live)
        light_and_frame(stage, walk)
        refresh()
    feet = [f"/Unit_000/{s}_ankle_roll_link" for s in ("left", "right")]
    for foot in feet:
        PhysxSchema.PhysxContactReportAPI.Apply(
            stage.GetPrimAtPath(foot)
        ).CreateThresholdAttr(0.0)
    sid = ctx.get_stage_id()
    sim = omni.physx.get_physx_simulation_interface()
    if not sim.attach_stage(sid):
        raise RuntimeError("Stage attach failed")
    rows = []
    try:
        sim.simulate(dt, 0.0)
        sim.fetch_results()
        view = tensors.create_simulation_view("numpy", sid)
        deck = view.create_rigid_body_view("/Deck")
        robot = view.create_articulation_view("/Unit_000/pelvis")
        contacts = [view.create_rigid_contact_view(f, ["/Deck"], 128) for f in feet]
        masses = robot.get_masses().reshape(-1).astype(float)

        def momentum():
            return masses @ robot.get_link_velocities()[0, :, :3]

        if walk:
            from gait import Gait

            gait = Gait(robot)
            links = list(robot.shared_metatype.link_names)
            frames = []
        warmup = max(1, round(settle * hz))
        for i in range(1, warmup):
            if walk and i % (hz // 50) == 0:
                gait.update(i * dt)
            sim.simulate(dt, i * dt)
            sim.fetch_results()
            refresh(i)
        if buffered:
            paths = list(robot.link_paths[0])

            def sample(t):
                samples.append(
                    (
                        t,
                        float(deck.get_transforms()[0, 1]),
                        robot.get_link_transforms()[0].copy(),
                    )
                )

            sample(0.0)
            started = time.perf_counter()
        initial_momentum = momentum()
        impulse = np.zeros(3)
        target = deck.get_transforms().copy()
        indices = np.array([0], np.int32)
        q = force = work = loss = 0.0
        v = 0.02 if mode == "coupled" else 0.0
        e0 = bridge.energy(q, v)
        for i in range(1, round(duration * hz) + 1):
            t = i * dt
            if walk and (warmup + i - 1) % (hz // 50) == 0:
                gait.update((warmup + i - 1) * dt)
            q0 = q
            if mode == "prescribed":
                q = 0.005 * (1 - math.cos(2 * math.pi * t))
            elif mode == "coupled":
                q, v = bridge.step(q, v, force, dt)
                loss += bridge.c * (q - q0) ** 2 / dt
            target[0, 1] = q
            deck.set_kinematic_targets(target, indices)
            sim.simulate(dt, (warmup + i - 1) * dt)
            sim.fetch_results()
            if buffered and (
                i * 50 // hz != (i - 1) * 50 // hz or i == round(duration * hz)
            ):
                sample(t)
            refresh(i if buffered or i != round(duration * hz) else 0)
            actual = float(deck.get_transforms()[0, 1])
            velocity = float(deck.get_velocities()[0, 1])
            norm = [
                c.get_normal_contact_force_matrix(dt)[0, 0].copy() for c in contacts
            ]
            friction = [
                c.get_friction_contact_force_matrix(dt)[0, 0].copy() for c in contacts
            ]
            force = reaction([float(n[1] + f[1]) for n, f in zip(norm, friction)])
            impulse += dt * (np.sum(norm, axis=0) + np.sum(friction, axis=0))
            impulse[2] -= dt * 9.81 * masses.sum()
            residual = momentum() - initial_momentum - impulse
            work += force * (q - q0)
            data = {
                "time_s": t,
                "mass_kg": float(masses.sum()),
                "momentum_error_y_ns": residual[1],
                "momentum_error_z_ns": residual[2],
                "target_y_m": q,
                "y_m": actual,
                "target_v_m_s": (q - q0) / dt,
                "v_m_s": velocity,
                "deck_reaction_y_n": force,
                "work_j": work,
                "pelvis_z_m": float(robot.get_root_transforms()[0, 2]),
            }
            if walk:
                if replay and i % (hz // 25) == 0:
                    positions = robot.get_link_transforms()[0, :, :3].astype(float)
                    frames.append([t, actual, force, positions.round(5).tolist()])
                data["pelvis_x_m"] = float(robot.get_root_transforms()[0, 0])
            if mode == "coupled":
                data.update(
                    energy_j=bridge.energy(q, v),
                    loss_j=loss,
                    lag_residual_j=bridge.energy(q, v) - e0 + loss - work,
                )
            for side, n, f in zip(("left", "right"), norm, friction):
                for axis, normal, tangent in zip("xyz", n, f):
                    data[f"{side}_normal_{axis}_n"] = float(normal)
                    data[f"{side}_friction_{axis}_n"] = float(tangent)
            rows.append(data)
        if walk and replay:
            template = (
                Path(__file__).with_name("replay.html").read_text(encoding="utf8")
            )
            payload = json.dumps([links, frames], allow_nan=False)
            replay.write_text(template.replace("/*DATA*/", payload), encoding="utf8")
    finally:
        sim.detach_stage()
    if buffered:
        from playback import play

        print("MEASUREMENT_WALL_S", time.perf_counter() - started, flush=True)
        play(stage, viewer, paths, samples)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hz", type=int, nargs="+", default=None)
    p.add_argument(
        "--modes",
        choices=["stationary", "prescribed", "coupled"],
        nargs="+",
        default=None,
    )
    p.add_argument(
        "--settle",
        type=float,
        default=0.5,
        help="Fixed-deck settling seconds, minimum one initialization step",
    )
    p.add_argument("--seconds", type=float, default=2.0)
    p.add_argument(
        "--gui",
        action="store_true",
        help="Show timed playback in Isaac Sim after computing the trace",
    )
    p.add_argument(
        "--hold",
        action="store_true",
        help="With --gui, keep the final frame open until the window is closed",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("results/platform") / time.strftime("%Y%m%d-%H%M%S"),
    )
    p.add_argument("--no-ros-env", action="store_true", help=argparse.SUPPRESS)
    p.add_argument(
        "--live",
        action="store_true",
        help="Show physics as it runs instead of timed playback",
    )
    p.add_argument(
        "--quality", action="store_true", help="Use 720p and four samples per pixel"
    )
    p.add_argument("--walk", action="store_true")
    p.add_argument("--mass-kg", type=float, default=Mode.mass_kg)
    p.add_argument("--frequency-hz", type=float, default=Mode.frequency_hz)
    p.add_argument("--damping-ratio", type=float, default=Mode.damping_ratio)
    a = p.parse_args()
    a.hz = a.hz or ([500] if a.walk else [120, 240])
    a.modes = a.modes or (
        ["coupled"] if a.walk else ["stationary", "prescribed", "coupled"]
    )
    if a.walk and any(h % 50 for h in a.hz):
        p.error("--walk requires a multiple of 50 Hz, use --hz 500")
    if min(a.hz) < 60 or a.seconds < 0.5 or a.settle < 0:
        p.error("Use >=60 Hz and >=0.5 s")
    if (a.live or a.quality) and not a.gui:
        p.error("--live and --quality require --gui")
    if a.hold and not a.gui:
        p.error("--hold requires --gui")
    sys.argv = sys.argv[:1]
    a.out.mkdir(parents=True, exist_ok=False)
    bridge = Mode(a.mass_kg, a.frequency_hz, a.damping_ratio)
    app = start(render=a.gui, gui=a.gui, quality=a.quality)
    status = 1
    try:
        for mode in a.modes:
            for hz in a.hz:
                rows = run(
                    mode,
                    hz,
                    a.seconds,
                    bridge,
                    a.settle,
                    app if a.gui else None,
                    a.walk,
                    a.out / f"{mode}-{hz}.html",
                    a.live,
                )
                path = a.out / f"{mode}-{hz}"
                with path.with_suffix(".csv").open("x", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=rows[0])
                    writer.writeheader()
                    writer.writerows(rows)
                summary = {
                    "mode": mode,
                    "max_momentum_error_y_ns": max(
                        abs(r["momentum_error_y_ns"]) for r in rows
                    ),
                    "max_momentum_error_z_ns": max(
                        abs(r["momentum_error_z_ns"]) for r in rows
                    ),
                    "hz": hz,
                    "seconds": a.seconds,
                    "settle_steps": max(1, round(a.settle * hz)),
                    "rms_reaction_n": math.sqrt(
                        sum(r["deck_reaction_y_n"] ** 2 for r in rows) / len(rows)
                    ),
                    "bridge": asdict(bridge),
                    "max_position_error_m": max(
                        abs(r["y_m"] - r["target_y_m"]) for r in rows
                    ),
                    "max_velocity_error_m_s": max(
                        abs(r["v_m_s"] - r["target_v_m_s"]) for r in rows
                    ),
                    "peak_reaction_n": max(abs(r["deck_reaction_y_n"]) for r in rows),
                    "mean_support_n": sum(
                        r["left_normal_z_n"] + r["right_normal_z_n"] for r in rows
                    )
                    / len(rows),
                    "min_pelvis_m": min(r["pelvis_z_m"] for r in rows),
                    "work_j": rows[-1]["work_j"],
                    "lag_residual_j": rows[-1].get("lag_residual_j"),
                }
                if a.walk:
                    summary.update(
                        gait="unitree-motion",
                        command_m_s=0.5,
                        peak_deck_mm=1000 * max(abs(r["y_m"]) for r in rows),
                        travel_m=rows[-1]["pelvis_x_m"] - rows[0]["pelvis_x_m"],
                    )
                print("CONTACT", summary, flush=True)
                path.with_suffix(".json").write_text(
                    json.dumps(summary, indent=2, allow_nan=False)
                )
                if (
                    (a.walk and summary["min_pelvis_m"] < 0.5)
                    or summary["mean_support_n"] <= 0
                    or summary["max_momentum_error_y_ns"] > 0.001
                    or summary["max_momentum_error_z_ns"] > 0.001
                    or summary["max_position_error_m"] > 1e-5
                    or summary["max_velocity_error_m_s"] > 1e-4
                    or (mode == "prescribed" and summary["peak_reaction_n"] < 0.01)
                ):
                    raise RuntimeError("Contact or surface-motion validation failed")
        status = 0
        if a.hold:
            print("GUI_HOLD Close the simulator window to exit", flush=True)
            while app.is_running():
                app.update()
    except Exception:  # noqa: BLE001 - Kit requires explicit nonzero shutdown
        traceback.print_exc()
    finally:
        print("PLATFORM_STATUS", status, flush=True)
        app.close(exit_code=status)
    return status


if __name__ == "__main__":
    sys.exit(main())
