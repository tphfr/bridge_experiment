import os
from pathlib import Path


def start(render=False, gui=False, quality=False):
    from isaacsim import SimulationApp

    return SimulationApp(
        {
            "headless": not gui,
            **(
                {
                    "renderer": "PathTracing",
                    "samples_per_pixel_per_frame": 4 if quality else 1,
                    "denoiser": True,
                }
                if gui
                else {}
            ),
            "width": (1280 if quality else 960) if gui else 640,
            "height": (720 if quality else 540) if gui else 480,
            "disable_viewport_updates": not (render or gui),
            "extra_args": [
                "--portable-root",
                str(Path(".kit").resolve()),
                "--/app/settings/persistent=false",
                "--/app/fastShutdown=true",
                "--/app/asyncRendering=false",
            ],
        }
    )


def light_and_frame(stage, walk=False, crowd=False, *, wide=False, long_span=False):
    """Light the stage and aim the active GUI viewport at the origin."""
    from pxr import Gf, UsdGeom, UsdLux

    dome = UsdLux.DomeLight.Define(stage, "/DomeLight")
    dome.CreateIntensityAttr(800.0)
    sun = UsdLux.DistantLight.Define(stage, "/DistantLight")
    sun.CreateIntensityAttr(2500.0)
    sun.CreateAngleAttr(1.0)
    UsdGeom.Xformable(sun.GetPrim()).AddRotateXYZOp().Set(Gf.Vec3f(45.0, 0.0, 30.0))
    eye = [2.2, -2.6, 1.35]
    target = [0.0, 0.0, 0.6]
    if walk:
        eye, target = [3.1, -4.0, 1.85], [1.65, 0.0, 0.65]
    if crowd:
        eye, target = [6.5, -9.0, 7.5], [-0.5, 0.0, 0.45]
    if wide:
        eye, target = [2.0, -13.0, 10.5], [0.0, 0.0, 0.5]
    if long_span:
        eye, target = [0.0, -26.0, 21.0], [0.0, 0.0, 0.5]
    camera = UsdGeom.Camera.Define(stage, "/BridgeViewCamera")
    camera.CreateFocalLengthAttr(15.0 if wide or long_span else 18.0)
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.01, 1000.0))
    try:
        from isaacsim.core.utils.viewports import set_camera_view

        set_camera_view(eye=eye, target=target, camera_prim_path="/BridgeViewCamera")
    except Exception as exc:  # noqa: BLE001 - helper differs between Kit builds
        print("CAMERA_HELPER_FALLBACK", repr(exc), flush=True)
        g_eye = Gf.Vec3d(*eye)
        g_target = Gf.Vec3d(*target)
        forward = (g_target - g_eye).GetNormalized()
        right = Gf.Cross(forward, Gf.Vec3d(0.0, 0.0, 1.0)).GetNormalized()
        up = Gf.Cross(right, forward).GetNormalized()
        UsdGeom.Xformable(camera.GetPrim()).AddTransformOp().Set(
            Gf.Matrix4d(
                right[0],
                right[1],
                right[2],
                0.0,
                up[0],
                up[1],
                up[2],
                0.0,
                -forward[0],
                -forward[1],
                -forward[2],
                0.0,
                g_eye[0],
                g_eye[1],
                g_eye[2],
                1.0,
            )
        )
    try:
        from omni.kit.viewport.utility import get_active_viewport

        viewport = get_active_viewport()
        if viewport is None:
            print("CAMERA_VIEWPORT_FALLBACK no active viewport", flush=True)
        else:
            viewport.camera_path = "/BridgeViewCamera"
            print("GUI_VIEWPORT", viewport.camera_path, flush=True)
    except Exception as exc:  # noqa: BLE001 - leave default camera if unavailable
        print("CAMERA_VIEWPORT_FALLBACK", repr(exc), flush=True)


def asset_path():
    p = os.environ.get("G1_USD", "")
    if not p or not Path(p).is_file():
        raise FileNotFoundError(
            "Set G1_USD to a local G1 asset including its configuration layers"
        )
    return str(Path(p).resolve()).replace("\\", "/")
