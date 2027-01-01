"""G1s walking on laterally coupled bridge sections."""

import argparse
import csv
import json
import subprocess
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

from benchmark import make_stage
from native import light_and_frame, start
from playback import play

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HZ = 500
DT = 1 / HZ
WARMUP = 250
ANKLE_ARMATURE = 0.005  # kg m^2, illustrative reflected motor inertia


def deck_width(count):
    # Leave room for lateral drift during the longer ten-section walk.
    return 15.0 if count == 10 else 7.5


def deck_paths(count):
    return [f"/Section_{i}" for i in range(count)]


def robot_paths(count):
    units = [f"/Unit_{i:03}" for i in range(count)]
    feet = [
        f"{unit}/{side}_ankle_roll_link" for unit in units for side in ("left", "right")
    ]
    return units, feet


def build(stage, people, count):
    from pxr import PhysxSchema

    units, feet = robot_paths(len(people))
    solver = make_stage(stage, len(people), "g1", False, HZ, "air")
    # One velocity iteration let ankle roll exceed its speed cap. PhysX then
    # clamped the joint on the next step, changing momentum outside foot contact.
    solver.update(
        type="TGS", velocity_iterations=8, added_ankle_armature_kg_m2=ANKLE_ARMATURE
    )
    for path, person in zip(units, people):
        PhysxSchema.PhysxArticulationAPI(
            stage.GetPrimAtPath(path + "/pelvis")
        ).CreateSolverVelocityIterationCountAttr(solver["velocity_iterations"])
        stage.GetPrimAtPath(path).GetAttribute("xformOp:translate:spawn").Set(
            (person["x_m"], person["y_m"], 0.805)
        )
    for foot in feet:
        PhysxSchema.PhysxContactReportAPI.Apply(
            stage.GetPrimAtPath(foot)
        ).CreateThresholdAttr(0.0)
    add_sections(stage, deck_paths(count), physics=True)
    return solver


def add_sections(stage, sections, *, physics):
    from pxr import UsdGeom, UsdPhysics

    for i, path in enumerate(sections):
        cube = UsdGeom.Cube.Define(stage, path)
        cube.CreateSizeAttr(1.0)
        cube.AddTranslateOp().Set((4 * (i - (len(sections) - 1) / 2), 0, -0.1))
        cube.AddScaleOp().Set((4, deck_width(len(sections)), 0.2))
        cube.CreateDisplayColorAttr(
            [(0.13 + 0.09 * (i % 2), 0.24 + 0.09 * (i % 2), 0.35)]
        )
        if physics:
            UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
            UsdPhysics.RigidBodyAPI.Apply(cube.GetPrim()).CreateKinematicEnabledAttr(
                True
            )
        for j, y in enumerate((-0.48, 0.48)):
            stripe = UsdGeom.Cube.Define(stage, f"{path}/Edge{j}")
            stripe.CreateSizeAttr(1.0)
            stripe.AddTranslateOp().Set((0, y, 0.505))
            stripe.AddScaleOp().Set((0.99, 0.012, 0.01))
            stripe.CreateDisplayColorAttr([(1.0, 0.65, 0.08)])


def measure(view, sim, people, bridge, args):
    import numpy as np
    from gait import Gait

    ids = np.array([0], np.int32)
    sections = deck_paths(bridge.count)
    decks = [view.create_rigid_body_view(path) for path in sections]
    targets = [d.get_transforms().copy() for d in decks]
    units, foot_paths = robot_paths(len(people))
    bots = [view.create_articulation_view(p + "/pelvis") for p in units]
    sensors = [view.create_rigid_contact_view(f, sections, 512) for f in foot_paths]
    policies = []
    masses = []
    for bot, p in zip(bots, people):
        # Resolve short ankle contact transients without changing speed caps.
        armature = bot.get_dof_armatures().copy()
        names = list(bot.shared_metatype.dof_names)
        for side in ("left", "right"):
            for axis in ("roll", "pitch"):
                armature[0, names.index(f"{side}_ankle_{axis}_joint")] += ANKLE_ARMATURE
        bot.set_dof_armatures(armature, ids)
        np.testing.assert_allclose(bot.get_dof_armatures(), armature)
        scale = p["mass_scale"]
        m = bot.get_masses().copy() * scale
        inertia = bot.get_inertias().copy() * scale
        bot.set_masses(m, ids)
        bot.set_inertias(inertia, ids)
        np.testing.assert_allclose(bot.get_masses(), m, rtol=1e-5)
        np.testing.assert_allclose(bot.get_inertias(), inertia, rtol=1e-5, atol=1e-8)
        masses.append(m.flatten().astype(float))
        p["mass_kg"] = float(masses[-1].sum())
        policies.append(
            Gait(
                bot,
                speed_m_s=p["speed_m_s"],
                period_s=p["period_s"],
                stride_scale=p["stride_scale"],
            )
        )
    paths = [path for bot in bots for path in bot.link_paths[0]]
    ankles = [
        [
            list(b.shared_metatype.link_names).index(side + "_ankle_roll_link")
            for side in ("left", "right")
        ]
        for b in bots
    ]
    # Check speed limits before PhysX can clamp an overspeed joint on the next step.
    limits = np.stack([b.get_dof_max_velocities()[0] for b in bots])
    peak_speed = np.zeros(len(bots))
    samples = []

    def momentum():
        return np.array(
            [m @ bot.get_link_velocities()[0, :, :3] for m, bot in zip(masses, bots)]
        )

    q = np.zeros(bridge.count)
    v = np.full(bridge.count, args.kick)
    load = np.zeros(bridge.count)
    rows = []
    impulse = np.zeros((len(people), 3))
    steps = round(args.seconds * HZ)
    if len(people) == 50:
        print("Warming up 50 walkers...", flush=True)
    for tick in range(1, WARMUP + steps):
        if tick % 10 == 0:
            for gait in policies:
                gait.update(tick * DT)
        i = tick - WARMUP + 1
        if len(people) == 50 and tick % 50 == 0:
            print(f"Physics step {tick}/{WARMUP + steps - 1}", flush=True)
        if i == 1:
            initial = momentum()
            origins = np.array([b.get_root_transforms()[0, 0] for b in bots])
        if i > 0:
            q, v = bridge.step(q, v, load)
            for d, target, y in zip(decks, targets, q):
                target[0, 1] = y
                d.set_kinematic_targets(target, ids)
        sim.simulate(DT, tick * DT)
        sim.fetch_results()
        speeds = np.stack([b.get_dof_velocities()[0] for b in bots])
        ratios = np.abs(speeds) / limits
        if ratios.max() > 1.001 and peak_speed.max() <= 1.001:
            robot, joint = np.unravel_index(ratios.argmax(), ratios.shape)
            print(
                "OVERSPEED",
                i,
                robot,
                bots[robot].shared_metatype.dof_names[joint],
                speeds[robot, joint],
                limits[robot, joint],
                flush=True,
            )
        peak_speed = np.maximum(peak_speed, ratios.max(axis=1))
        if i < 0:
            continue
        if i % HZ == 0:
            print("Measured seconds", i // HZ, flush=True)
        actual = np.array([d.get_transforms()[0, 1] for d in decks])
        if args.record and (i % 10 == 0 or i == steps):
            samples.append(
                (
                    i * DT,
                    actual,
                    np.concatenate([b.get_link_transforms()[0] for b in bots]),
                )
            )
        if i == 0:
            continue
        # Each sensor sees all section colliders, including simultaneous seam contacts.
        normal = np.array(
            [c.get_normal_contact_force_matrix(DT)[0].copy() for c in sensors], float
        )
        friction = np.array(
            [c.get_friction_contact_force_matrix(DT)[0].copy() for c in sensors], float
        )
        contact = (normal + friction).reshape(len(people), 2, bridge.count, 3)
        load = -contact[:, :, :, 1].sum(axis=(0, 1))
        impulse += DT * contact.sum(axis=(1, 2))
        delta = momentum() - initial
        error = delta - impulse
        worst = int(np.argmax(np.abs(error[:, 1])))
        residual = abs(error[worst, 1])
        if (len(people) == 50 and i % 500 == 0) or (
            residual > 0.001 and (not rows or rows[-1]["momentum_error_y_ns"] <= 0.001)
        ):
            print(
                "BALANCE",
                i,
                residual,
                worst,
                flush=True,
            )
        row = {
            "time_s": i * DT,
            "target_error_m": float(np.max(np.abs(actual - q))),
            "momentum_error_y_ns": float(residual),
        }
        for j in range(bridge.count):
            row[f"deck{j}_y_m"] = float(actual[j])
            row[f"deck{j}_v_m_s"] = float(decks[j].get_velocities()[0, 1])
            row[f"deck{j}_load_y_n"] = float(load[j])
        for j, b in enumerate(bots):
            row[f"g{j}_delta_p_y_ns"] = float(delta[j, 1])
            row[f"g{j}_error_y_ns"] = float(error[j, 1])
            xyz = b.get_root_transforms()[0, :3]
            for axis, val in zip("xyz", xyz):
                row[f"g{j}_{axis}_m"] = float(val)
            feet = b.get_link_transforms()[0, ankles[j], :3]
            for k, side in enumerate(("left", "right")):
                row[f"g{j}_{side}_x_m"] = float(feet[k, 0])
                row[f"g{j}_{side}_y_m"] = float(feet[k, 1])
                row[f"g{j}_{side}_z_n"] = contact[j, k, :, 2].sum()
                row[f"g{j}_{side}_friction_y_n"] = friction[2 * j + k, :, 1].sum()
                for s, fy in enumerate(contact[j, k, :, 1]):
                    row[f"g{j}_{side}_deck{s}_y_n"] = fy
                    row[f"g{j}_{side}_deck{s}_z_n"] = contact[j, k, s, 2]
        rows.append(row)
    for j, p in enumerate(people):
        p["peak_joint_speed_ratio"] = float(peak_speed[j])
        p["travel_m"] = float(rows[-1][f"g{j}_x_m"] - origins[j])
        p["min_pelvis_m"] = min(r[f"g{j}_z_m"] for r in rows)
        p["mean_support_n"] = float(
            np.mean([r[f"g{j}_left_z_n"] + r[f"g{j}_right_z_n"] for r in rows])
        )
    return rows, paths, samples


def experiment(args):
    import carb
    import numpy as np
    import omni.physx
    import omni.usd
    from omni.physics import tensors

    from bridge_experiment.segments import Segments, walkers

    people = walkers(args.seed, args.robots, sections=args.segments)
    bridge = Segments(DT, count=args.segments)
    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    settings = carb.settings.get_settings()
    settings.set_bool("/physics/updateToUsd", False)
    settings.set_bool("/physics/suppressReadback", False)
    solver = build(stage, people, args.segments)
    sid = ctx.get_stage_id()
    sim = omni.physx.get_physx_simulation_interface()
    if not sim.attach_stage(sid):
        raise RuntimeError("Stage attach failed")
    try:
        sim.simulate(DT, 0.0)
        sim.fetch_results()
        view = tensors.create_simulation_view("numpy", sid)
        rows, paths, samples = measure(view, sim, people, bridge, args)
    finally:
        sim.detach_stage()
    with (args.out / "crowd.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "segments": bridge.count,
        "robots": len(people),
        "seed": args.seed,
        "hz": HZ,
        "seconds": len(rows) * DT,
        "warmup_steps": WARMUP,
        "kick_m_s": args.kick,
        "solver": solver,
        "policy": "unitree-motion",
        "walkers": people,
        "section_size_m": [4, deck_width(bridge.count), 0.2],
        "support": asdict(bridge.support),
        "neighbor_ratio": bridge.coupling,
        "peak_mm": [
            1000 * max(abs(r[f"deck{j}_y_m"]) for r in rows)
            for j in range(bridge.count)
        ],
        "max_momentum_error_y_ns": max(r["momentum_error_y_ns"] for r in rows),
        "max_target_error_m": max(r["target_error_m"] for r in rows),
    }
    (args.out / "crowd.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    report = summary.copy()
    if len(people) == 50:
        del report["walkers"]
    print("CROWD", report, flush=True)
    if (
        summary["max_target_error_m"] > 1e-5
        or summary["max_momentum_error_y_ns"] > 0.001
        or not np.isfinite(np.array([list(r.values()) for r in rows])).all()
        or any(p["min_pelvis_m"] < 0.5 or p["mean_support_n"] <= 0 for p in people)
    ):
        raise RuntimeError(
            "Check contact balance, deck tracking and falls in crowd.json"
        )
    if args.record:
        times, offsets, poses = zip(*samples, strict=True)
        np.savez(
            args.out / "poses.npz",
            paths=paths,
            times=times,
            offsets=offsets,
            poses=poses,
        )


def replay(folder, app):
    import numpy as np
    import omni.usd
    from native import asset_path
    from pxr import UsdGeom

    with np.load(folder / "poses.npz") as data:
        paths = data["paths"].tolist()
        samples = list(zip(data["times"], data["offsets"], data["poses"], strict=True))
    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    instancer = UsdGeom.PointInstancer.Define(stage, "/Crowd")
    robot = stage.DefinePrim("/Crowd/G1", "Xform")
    robot.GetReferences().AddReference(asset_path())
    if not robot.GetVariantSet("Physics").SetVariantSelection("None"):
        raise RuntimeError("G1 visual variant unavailable")
    # Keep the source hierarchy off the deck. Instance transforms use only
    # each prototype root and its descendants, excluding this parent.
    UsdGeom.Xformable(robot).AddTranslateOp(opSuffix="source").Set((0, 0, -100))
    prototypes = {}
    indices = []
    for path in paths:
        link = "/Crowd/G1/" + path.split("/", 2)[2]
        if link not in prototypes:
            UsdGeom.Xformable(stage.GetPrimAtPath(link)).ClearXformOpOrder()
            prototypes[link] = len(prototypes)
        indices.append(prototypes[link])
    instancer.CreatePrototypesRel().SetTargets(list(prototypes))
    instancer.CreateProtoIndicesAttr(indices)
    instancer.CreatePositionsAttr()
    instancer.CreateOrientationsAttr()
    sections = deck_paths(len(samples[0][1]))
    add_sections(stage, sections, physics=False)
    count = len({path.split("/")[1] for path in paths})
    light_and_frame(stage, crowd=True, wide=count > 5, long_span=len(sections) == 10)
    print("PLAYBACK_START", count, "robots", len(samples), "samples", flush=True)
    play(stage, app, [], samples, sections, instancer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robots", type=int, choices=(5, 50), default=5)
    parser.add_argument("--segments", type=int, choices=(5, 10), default=5)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--gui", action="store_true", help="Compute then watch the run")
    parser.add_argument("--replay", type=Path, help="Watch a recorded output folder")
    parser.add_argument("--hold", action="store_true")
    parser.add_argument(
        "--seconds",
        type=float,
        help="Default: 10 for ten sections, 5 for five sections",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--kick", type=float, default=0.0, help="Initial lateral velocity in m/s"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("results/crowd") / time.strftime("%Y%m%d-%H%M%S"),
    )
    parser.add_argument("--no-ros-env", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.seconds is None:
        args.seconds = float(args.segments)
    if args.replay:
        args.gui = True
        if not (args.replay / "poses.npz").is_file():
            parser.error("Replay requires a folder recorded with --gui or --record")
    if args.seconds < 0.5 or args.seed < 0 or (args.hold and not args.gui):
        parser.error("Use >=0.5 s, nonnegative seed and --gui for --hold")
    sys.argv = sys.argv[:1]
    if not args.replay:
        out = args.out
        if out.exists():
            if not out.is_dir():
                parser.error(f"--out {out} exists and is not a directory")
            if any(out.iterdir()):
                stamp = time.strftime("%Y%m%d-%H%M%S")
                candidate = out.with_name(f"{out.name}-{stamp}")
                suffix = 2
                while candidate.exists():
                    candidate = out.with_name(f"{out.name}-{stamp}-{suffix}")
                    suffix += 1
                out = candidate
        out.mkdir(parents=True, exist_ok=True)
        args.out = out
        print("OUTPUT_DIR", args.out, flush=True)
        if args.gui:
            # Keep Kit rendering isolated from the PhysX tensor session.
            print(
                f"Computing {args.robots} walkers before opening the viewer...",
                flush=True,
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--record",
                    "--segments",
                    str(args.segments),
                    "--robots",
                    str(args.robots),
                    "--out",
                    str(out),
                    "--seconds",
                    str(args.seconds),
                    "--seed",
                    str(args.seed),
                    "--kick",
                    str(args.kick),
                ],
                check=False,
            )
            if result.returncode:
                return result.returncode
            args.replay = out
    app = start(gui=args.gui)
    status = 1
    try:
        if args.gui:
            replay(args.replay, app)
        else:
            experiment(args)
        status = 0
        if args.hold:
            print("GUI_HOLD Close the window to exit", flush=True)
            while app.is_running():
                app.update()
    except Exception:  # noqa: BLE001 - ensure Kit shuts down with failure status
        traceback.print_exc()
    finally:
        print("CROWD_STATUS", status, flush=True)
        app.close(exit_code=status)
    return status


if __name__ == "__main__":
    sys.exit(main())
