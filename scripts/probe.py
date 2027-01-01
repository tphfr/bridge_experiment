import sys

from native import asset_path, start

sys.argv = sys.argv[:1]
app = start()
try:
    import omni.physx
    import omni.usd
    from omni.physics import tensors
    from pxr import PhysxSchema, Usd, UsdGeom, UsdPhysics

    stage = omni.usd.get_context().get_stage()
    robot = stage.DefinePrim("/G1", "Xform")
    robot.GetReferences().AddReference(asset_path())
    print(
        "VARIANTS",
        [
            (
                n,
                robot.GetVariantSet(n).GetVariantNames(),
                robot.GetVariantSet(n).GetVariantSelection(),
            )
            for n in robot.GetVariantSets().GetNames()
        ],
        flush=True,
    )
    print(
        "ROBOT",
        [
            (str(p.GetPath()), p.GetAppliedSchemas())
            for p in Usd.PrimRange(robot)
            if p.HasAPI(UsdPhysics.ArticulationRootAPI)
            or (p.HasAPI(UsdPhysics.RigidBodyAPI) and "ankle" in p.GetName())
        ],
        flush=True,
    )
    print(
        "BOUNDS",
        UsdGeom.BBoxCache(0, ["default", "render", "proxy"])
        .ComputeWorldBound(robot)
        .ComputeAlignedRange(),
        flush=True,
    )
    print(
        "LAYERS",
        [
            x.GetExternalReferences()
            for x in stage.GetUsedLayers()
            if "three_fingers" in x.identifier
        ],
        flush=True,
    )
    phys = omni.physx.get_physx_simulation_interface()
    scene = UsdPhysics.Scene.Define(stage, "/physics")
    PhysxSchema.PhysxSceneAPI.Apply(scene.GetPrim()).CreateEnableGPUDynamicsAttr(False)
    sid = omni.usd.get_context().get_stage_id()
    print("ATTACH", phys.attach_stage(sid), flush=True)
    phys.simulate(1 / 120, 0)
    phys.fetch_results()
    view = tensors.create_simulation_view("numpy", sid)
    print("VIEW", view.device_ordinal, flush=True)
    a = view.create_articulation_view("/G1/pelvis")
    print("ART", a.count, a.prim_paths, a.get_root_transforms(), flush=True)
    phys.detach_stage()
finally:
    app.close(exit_code=int(sys.exc_info()[0] is not None))
