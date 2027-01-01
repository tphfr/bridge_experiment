"""Time synchronous PhysX steps. All variants are passive, without a gait policy."""

import argparse
import csv
import json
import math
import subprocess
import sys
import time
import traceback
from pathlib import Path

from native import asset_path, start


def make_stage(stage, n, kind, gpu, hz, variant, platform=False):
    from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics

    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    scene = UsdPhysics.Scene.Define(stage, "/Scene")
    scene.CreateGravityDirectionAttr((0, 0, -1))
    scene.CreateGravityMagnitudeAttr(9.81)
    api = PhysxSchema.PhysxSceneAPI.Apply(scene.GetPrim())
    api.CreateEnableGPUDynamicsAttr(gpu)
    api.CreateBroadphaseTypeAttr("GPU" if gpu else "MBP")
    api.CreateSolverTypeAttr("TGS")
    api.CreateTimeStepsPerSecondAttr(hz)

    def box(path, pos, size):
        c = UsdGeom.Cube.Define(stage, path)
        c.CreateSizeAttr(1.0)
        c.AddTranslateOp().Set(Gf.Vec3d(*pos))
        c.AddScaleOp().Set(Gf.Vec3f(*size))
        UsdPhysics.CollisionAPI.Apply(c.GetPrim())
        return c.GetPrim()

    if variant != "air":
        deck = box("/Deck", (0, 0, -0.1), (60, 60, 0.2))
        if platform:
            UsdPhysics.RigidBodyAPI.Apply(deck).CreateKinematicEnabledAttr(True)
    settings = {}
    side = math.ceil(math.sqrt(n))
    for i in range(n):
        x = 3.0 * (i % side - (side - 1) / 2)
        y = 3.0 * (i // side - (side - 1) / 2)
        path = f"/Unit_{i:03}"
        if kind == "box":
            UsdPhysics.RigidBodyAPI.Apply(box(path, (x, y, 0.26), (0.5, 0.5, 0.5)))
            continue
        robot = stage.DefinePrim(path, "Xform")
        robot.GetReferences().AddReference(asset_path())
        if variant == "full" and not robot.GetVariantSet("Physics").SetVariantSelection(
            "PhysX"
        ):
            raise RuntimeError("G1 PhysX variant unavailable")
        UsdGeom.Xformable(robot).AddTranslateOp(opSuffix="spawn").Set((x, y, 0.805))
        pelvis = stage.GetPrimAtPath(path + "/pelvis")
        if not pelvis or not pelvis.HasAPI(UsdPhysics.ArticulationRootAPI):
            raise RuntimeError("Missing G1 pelvis articulation root")
        art = PhysxSchema.PhysxArticulationAPI.Apply(pelvis)
        if variant == "self":
            art.CreateEnabledSelfCollisionsAttr(
                not art.GetEnabledSelfCollisionsAttr().Get()
            )
        if variant == "iterations":
            art.CreateSolverPositionIterationCountAttr(
                8 if art.GetSolverPositionIterationCountAttr().Get() != 8 else 16
            )
        settings = {
            "geometry": robot.GetVariantSet("Physics").GetVariantSelection(),
            "self_collision": art.GetEnabledSelfCollisionsAttr().Get(),
            "position_iterations": art.GetSolverPositionIterationCountAttr().Get(),
            "velocity_iterations": art.GetSolverVelocityIterationCountAttr().Get(),
        }
    return settings


def resources():
    try:
        return list(
            map(
                int,
                subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=utilization.gpu,memory.used",
                        "--format=csv,noheader,nounits",
                        "-i",
                        "0",
                    ],
                    text=True,
                    timeout=4,
                )
                .strip()
                .split(","),
            )
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return [None, None]


def trial(app, case):
    import carb
    import numpy as np
    import omni.kit.app
    import omni.physx
    import omni.usd
    import psutil
    from omni.physics import tensors

    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    n = case["count"]
    gpu = case["backend"] == "gpu"
    mode = case["variant"]
    dt = 1 / case["hz"]
    settings = carb.settings.get_settings()
    usd = mode in ("usd", "render", "poses")
    settings.set_bool("/physics/updateToUsd", usd)
    settings.set_bool("/physics/updateVelocitiesToUsd", usd and mode != "poses")
    settings.set_bool("/physics/suppressReadback", gpu and not usd)
    fabric = None
    if mode == "fabric":
        omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(
            "omni.physx.fabric", True
        )
        from omni.physxfabric import get_physx_fabric_interface

        fabric = get_physx_fabric_interface()
    outcome = make_stage(stage, n, case["kind"], gpu, case["hz"], mode)
    outcome.update(
        usd=settings.get("/physics/updateToUsd"),
        usd_velocity=settings.get("/physics/updateVelocitiesToUsd"),
        suppress_readback=settings.get("/physics/suppressReadback"),
        render=mode == "render",
        fabric=fabric is not None,
    )
    phys = omni.physx.get_physx_simulation_interface()
    sid = ctx.get_stage_id()
    if not phys.attach_stage(sid):
        raise RuntimeError("PhysX failed to attach")
    try:

        def step(i):
            t = time.perf_counter()
            phys.simulate(dt, i * dt)
            phys.fetch_results()
            mid = time.perf_counter()
            if fabric is not None:
                fabric.update(i * dt, dt)
            if mode == "render":
                app.update()
            return (mid - t, time.perf_counter() - t)

        for i in range(case["warmup"]):
            step(i)
        view = tensors.create_simulation_view("warp" if gpu else "numpy", sid)
        outcome["ordinal"] = view.device_ordinal
        from omni.physx.bindings import _physx
        from pxr import PhysicsSchemaTools

        stats = _physx.PhysicsSceneStats()
        iface = _physx.acquire_physx_statistics_interface()
        if iface.get_physx_scene_statistics(
            sid, PhysicsSchemaTools.sdfPathToInt("/Scene"), stats
        ):
            outcome.update(
                gpu_solver_bytes=stats.gpu_mem_heap_solver,
                gpu_heap_bytes=stats.gpu_mem_heap,
            )
        print("DEVICE", outcome, flush=True)
        if (view.device_ordinal >= 0 or outcome.get("gpu_solver_bytes", 0) > 0) != gpu:
            raise RuntimeError(f"Unexpected tensor device {view.device_ordinal}")
        if n:
            if case["kind"] == "g1":
                bodies = view.create_articulation_view("/Unit_*/pelvis")
                read = bodies.get_root_transforms
                outcome["dofs"] = bodies.max_dofs
            else:
                bodies = view.create_rigid_body_view("/Unit_*")
                read = bodies.get_transforms
            if bodies.count != n or len(set(bodies.prim_paths)) != n:
                raise RuntimeError("Unexpected body count")

            def poses():
                data = read()
                return (data.numpy() if gpu else data).copy()

            initial = poses()
            if len(set(map(tuple, initial[:, :2].round(1)))) != n:
                raise RuntimeError("Overlapping spawns")
        psutil.cpu_percent(percpu=True)
        t = time.perf_counter()
        times = [step(i + case["warmup"]) for i in range(case["steps"])]
        wall = time.perf_counter() - t
        outcome.update(
            cpu_percent=psutil.cpu_percent(percpu=True),
            ram_used_bytes=psutil.virtual_memory().used,
            rss_bytes=psutil.Process().memory_info().rss,
        )
        outcome["gpu_percent"], outcome["vram_mib"] = resources()
        if n:
            final = poses()
            if not np.isfinite(final).all():
                raise RuntimeError("Nonfinite transforms")
            if usd and case["kind"] == "g1":
                from pxr import UsdGeom

                outcome["usd_z"] = float(
                    UsdGeom.Xformable(stage.GetPrimAtPath("/Unit_000/pelvis"))
                    .ComputeLocalToWorldTransform(0)
                    .ExtractTranslation()[2]
                )
                unit_index = list(bodies.prim_paths).index("/Unit_000/pelvis")
                if abs(outcome["usd_z"] - float(final[unit_index, 2])) > 1e-5:
                    raise RuntimeError(
                        "USD pelvis writeback does not match the tensor pose"
                    )
            outcome.update(
                z_start=float(initial[:, 2].mean()), z_end=float(final[:, 2].mean())
            )
        return dict(
            **case,
            **outcome,
            wall_s=wall,
            steps_s=len(times) / wall,
            rtf=len(times) * dt / wall,
            mean_ms=1000 * wall / len(times),
            p95_ms=float(np.percentile(times, 95, axis=0)[1] * 1000),
            physics_ms=float(np.mean(times, axis=0)[0] * 1000),
            timings_s=times,
        )
    finally:
        phys.detach_stage()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--counts", type=int, nargs="+", default=[0, 1, 4, 16, 49])
    p.add_argument(
        "--backends", nargs="+", choices=["cpu", "gpu"], default=["cpu", "gpu"]
    )
    p.add_argument(
        "--variants",
        nargs="+",
        choices=[
            "base",
            "air",
            "self",
            "iterations",
            "full",
            "half_dt",
            "fabric",
            "poses",
            "usd",
            "render",
        ],
        default=["base"],
    )
    p.add_argument("--trials", type=int, default=3)
    p.add_argument("--hz", type=int, default=120)
    p.add_argument("--steps", type=int, default=120)
    p.add_argument("--warmup", type=int, default=30)
    p.add_argument(
        "--out",
        type=Path,
        default=Path("results/bench") / time.strftime("%Y%m%d-%H%M%S"),
    )
    p.add_argument("--no-ros-env", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    if (
        min(a.steps, a.warmup, a.trials, a.hz) < 1
        or min(a.counts) < 0
        or max(a.counts) > 100
    ):
        p.error("Require positive durations and trials, 0..100 units")
    a.out.mkdir(parents=True, exist_ok=False)
    sys.argv = sys.argv[:1]
    (a.out / "config.json").write_text(json.dumps(vars(a), default=str, indent=2))
    app = start("render" in a.variants)
    errors = 0
    try:
        for mode in a.variants:
            factor = 2 if mode == "half_dt" else 1
            for n in a.counts:
                for kind in ["box", "g1"] if n and mode == "base" else ["g1"]:
                    for backend in a.backends:
                        for rep in range(a.trials):
                            case = {
                                "kind": kind,
                                "count": n,
                                "variant": mode,
                                "backend": backend,
                                "trial": rep,
                                "hz": a.hz * factor,
                                "steps": a.steps * factor,
                                "warmup": a.warmup * factor,
                            }
                            (a.out / "last_started.json").write_text(json.dumps(case))
                            print("START", case, flush=True)
                            try:
                                result = trial(app, case)
                                print(
                                    "MEASURED",
                                    round(result["steps_s"], 2),
                                    result.get("z_end"),
                                    flush=True,
                                )
                            except Exception:  # noqa: BLE001 - persist native failures and return nonzero
                                errors += 1
                                result = dict(**case, error=traceback.format_exc())
                                traceback.print_exc()
                            with (a.out / "raw.jsonl").open("a") as f:
                                print(json.dumps(result), file=f)
                            if "error" in result:
                                break
    finally:
        rows = [
            json.loads(line) for line in (a.out / "raw.jsonl").read_text().splitlines()
        ]
        with (a.out / "summary.csv").open("w", newline="") as f:
            w = csv.DictWriter(
                f,
                sorted(set().union(*(r.keys() for r in rows)) - {"timings_s"}),
                extrasaction="ignore",
            )
            w.writeheader()
            w.writerows(rows)
        print("FAILED_CASES", errors, flush=True)
        app.close(exit_code=int(bool(errors or sys.exc_info()[0])))
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
