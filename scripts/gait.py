"""Unitree RL Gym G1 motion.pt adapter for the native PhysX tensor view."""

import hashlib
from pathlib import Path

import numpy as np


class Gait:
    def __init__(self, robot, *, speed_m_s=0.5, period_s=0.8, stride_scale=1.0):
        self.speed = speed_m_s
        self.period = period_s
        self.scale = np.ones(12, np.float32)
        # Scale sagittal hip, knee and ankle excursions, leaving roll/yaw balance intact.
        self.scale[[0, 3, 4, 6, 9, 10]] = stride_scale
        import torch

        path = Path(".kit/unitree-motion.pt")
        if (
            hashlib.sha256(path.read_bytes()).hexdigest()
            != "cf668f75b90d1abf73d2b87612a6e76bccc61ff7e083b63582d3f6aaa3c1759d"
        ):
            raise ValueError("Unexpected Unitree G1 checkpoint")
        torch.set_num_threads(1)
        self.policy = torch.jit.load(str(path), map_location="cpu").eval()
        self.robot = robot
        names = list(robot.shared_metatype.dof_names)
        self.legs = [
            names.index(f"{side}_{joint}_joint")
            for side in ("left", "right")
            for joint in (
                "hip_pitch",
                "hip_roll",
                "hip_yaw",
                "knee",
                "ankle_pitch",
                "ankle_roll",
            )
        ]
        self.ids = np.array([0], np.int32)
        self.rest = np.array([-0.1, 0, 0, 0.3, -0.2, 0] * 2, np.float32)
        self.action = np.zeros(12)
        self.targets = np.zeros_like(robot.get_dof_positions())
        self.targets[0, self.legs] = self.rest
        kp = robot.get_dof_stiffnesses().copy()
        kd = robot.get_dof_dampings().copy()
        kp[0, self.legs] = [100, 100, 100, 150, 40, 40] * 2
        kd[0, self.legs] = [2, 2, 2, 4, 2, 2] * 2
        robot.set_dof_stiffnesses(kp, self.ids)
        robot.set_dof_dampings(kd, self.ids)
        robot.set_dof_positions(self.targets, self.ids)
        robot.set_dof_position_targets(self.targets, self.ids)

    def update(self, t):
        import torch

        r = self.robot
        quat = r.get_root_transforms()[0, 3:7]
        xyz, w = quat[:3], quat[3]

        def local(v):
            cross = np.cross(xyz, v)
            return v + 2 * (np.cross(xyz, cross) - w * cross)

        phase = 2 * np.pi * t / self.period
        obs = np.concatenate(
            (
                local(r.get_root_velocities()[0, 3:]) * 0.25,
                local(np.array([0.0, 0.0, -1.0])),
                [2 * self.speed, 0.0, 0.0],
                r.get_dof_positions()[0, self.legs] - self.rest,
                r.get_dof_velocities()[0, self.legs] * 0.05,
                self.action,
                [np.sin(phase), np.cos(phase)],
            )
        ).astype(np.float32)
        with torch.no_grad():
            self.action = self.policy(torch.from_numpy(obs[None])).numpy().flatten()
        self.targets[0, self.legs] = self.rest + 0.25 * self.action * self.scale
        r.set_dof_position_targets(self.targets, self.ids)
