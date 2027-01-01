import sys
import types

import numpy as np

from scripts.playback import play


class FakeViewer:
    def __init__(self):
        self.updates = 0
        self.running = True

    def update(self):
        self.updates += 1

    def is_running(self):
        return self.running


class FakeOp:
    def __init__(self, default=None):
        self.default = default
        self.samples = []

    def Get(self):
        return self.default

    def Set(self, value):
        self.samples.append(value)


class FakeLink:
    def __init__(self, path):
        self.path = path
        self.op = FakeOp()
        self.reset = False

    def MakeMatrixXform(self):
        return self.op

    def SetResetXformStack(self, reset):
        self.reset = reset


class FakeDeckPrim:
    def __init__(self, position):
        self.op = FakeOp(position)

    def GetAttribute(self, name):
        assert name == "xformOp:translate"
        return self.op


class FakeStage:
    def __init__(self, links, decks):
        self.links = {path: FakeLink(path) for path in links}
        self.decks = {path: FakeDeckPrim(position) for path, position in decks.items()}

    def GetPrimAtPath(self, path):
        return self.links.get(path) or self.decks.get(path)


def test_playback_writes_poses_and_decks_directly(monkeypatch):
    viewer = FakeViewer()

    class Vec3d(tuple):
        def __new__(cls, x, y, z):
            return super().__new__(cls, (x, y, z))

    class Matrix4d:
        def __init__(self, _):
            self.rotation = None
            self.translation = None

        def SetRotate(self, rotation):
            self.rotation = rotation

        def SetTranslateOnly(self, translation):
            self.translation = translation

    class Quatd(tuple):
        def __new__(cls, w, x, y, z):
            return super().__new__(cls, (w, x, y, z))

    class ChangeBlock:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

    gf = types.SimpleNamespace(Vec3d=Vec3d, Matrix4d=Matrix4d, Quatd=Quatd)
    sdf = types.SimpleNamespace(ChangeBlock=ChangeBlock)
    pxr = types.ModuleType("pxr")
    pxr.Gf, pxr.Sdf = gf, sdf
    pxr.UsdGeom = types.SimpleNamespace(Xformable=lambda prim: prim)
    monkeypatch.setitem(sys.modules, "pxr", pxr)

    paths = [f"/Unit_{i:03}/pelvis" for i in range(5)]
    decks = [f"/Section_{i}" for i in range(5)]
    stage = FakeStage(paths, {p: (4 * (i - 2), 0, -0.1) for i, p in enumerate(decks)})
    samples = []
    for step in range(2):
        offsets = (np.arange(5) + step) * 0.001
        poses = np.array([[i + step * 0.1, i, 0.8, 0, 0, 0, 1] for i in range(5)])
        samples.append((step * 0.04, offsets, poses))
    play(stage, viewer, paths, samples, decks)

    assert viewer.running and viewer.updates >= 2
    for i, path in enumerate(paths):
        link = stage.links[path]
        assert link.reset is True
        assert len(link.op.samples) == 2
        assert link.op.samples[-1].translation == (i + 0.1, i, 0.8)
        deck = stage.decks[decks[i]]
        assert deck.op.samples == [
            (4 * (i - 2), offsets[i], -0.1) for _, offsets, _ in samples
        ]

    # Crowd playback batches world poses in USD's xyzw memory layout.
    positions, rotations = FakeOp(), FakeOp()
    array = types.SimpleNamespace(FromNumpy=np.asarray)
    pxr.Vt = types.SimpleNamespace(Vec3fArray=array, QuathArray=array)
    instancer = types.SimpleNamespace(
        GetPositionsAttr=lambda: positions, GetOrientationsAttr=lambda: rotations
    )
    samples[-1][2][0, 3:] = [0.5, -0.5, 0.5, 0.5]
    play(stage, viewer, [], samples, decks, instancer)
    for i, (_, _, poses) in enumerate(samples):
        np.testing.assert_array_equal(positions.samples[i], poses[:, :3])
        np.testing.assert_array_equal(rotations.samples[i], poses[:, 3:])
