"""Present sampled PhysX world poses after detaching the solver."""

import time


def play(stage, viewer, paths, samples, deck_paths=None, instancer=None):
    from pxr import Gf, Sdf, UsdGeom

    ops = []
    for path in paths:
        link = UsdGeom.Xformable(stage.GetPrimAtPath(path))
        ops.append(link.MakeMatrixXform())
        # Tensor poses already include the spawn transform.
        link.SetResetXformStack(True)
    decks = [
        stage.GetPrimAtPath(p).GetAttribute("xformOp:translate")
        for p in (deck_paths or ["/Deck"])
    ]
    positions = [deck.Get() for deck in decks]
    start = None
    shown = index = 0
    while True:
        if not viewer.is_running():
            raise RuntimeError("Simulator window closed during playback")
        _, lateral, poses = samples[index]
        with Sdf.ChangeBlock():
            offsets = lateral if deck_paths else [lateral]
            for deck, pos, y in zip(decks, positions, offsets, strict=True):
                deck.Set(Gf.Vec3d(pos[0], float(y), pos[2]))
            if instancer:
                from pxr import Vt

                instancer.GetPositionsAttr().Set(
                    Vt.Vec3fArray.FromNumpy(poses[:, :3].copy())
                )
                instancer.GetOrientationsAttr().Set(
                    Vt.QuathArray.FromNumpy(poses[:, 3:].astype("float16"))
                )
            else:
                for op, (x, y, z, qx, qy, qz, qw) in zip(
                    ops, poses.tolist(), strict=True
                ):
                    matrix = Gf.Matrix4d(1)
                    matrix.SetRotate(Gf.Quatd(qw, qx, qy, qz))
                    matrix.SetTranslateOnly(Gf.Vec3d(x, y, z))
                    op.Set(matrix)
        viewer.update()
        if shown == 0 and deck_paths:
            print("First pose rendered", flush=True)
            for _ in range(12):
                viewer.update()
            print("Walking...", flush=True)
        shown += 1
        if start is None:
            start = time.perf_counter()
        if index == len(samples) - 1:
            break
        index += 1
        elapsed = time.perf_counter() - start
        while index + 1 < len(samples) and samples[index + 1][0] <= elapsed:
            index += 1
        time.sleep(max(0, samples[index][0] - elapsed))
    print(
        "PLAYBACK",
        shown,
        "frames in",
        round(time.perf_counter() - start, 3),
        "s",
        flush=True,
    )
